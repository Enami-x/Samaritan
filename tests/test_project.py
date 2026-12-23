import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from repair.draft import TRIES, draft, main as draft_main
from repair.queue import Queue
from repair.scenarios import ProjectCase, project_name
from repair.state import Blocked, Case, NotReproduced
from repair.workers import ROOT
from repair.workflow import PRIVATE, run_case
from tests.test_sandbox import KEY, CaseTests, StandInTools
from verifier.project import SPEC, Project, StandIn, compare_calls, contains, same, verify_project
from verifier.provider import ProofBlocked


EXAMPLES = ROOT / "examples"
# What a correct repair of each example changes, and the checks its bug fails.
FIXES = {
    "github-issues": ("sync_issues.py", (
        ("        return json.load(response)\n",
         "        return json.load(response), response.headers.get('Link', '')\n"),
        ('    issues = fetch(f"{base}/repos/{repository}/issues?state=open&per_page=100")\n',
         '    url, issues = f"{base}/repos/{repository}/issues?state=open&per_page=100", []\n'
         "    while url:\n"
         "        page, links = fetch(url)\n"
         "        issues += page\n"
         "        url = next((part.split('>')[0].strip(' <') for part in links.split(',') if 'rel=\"next\"' in part), None)\n"),
    ), ("lists the issues on every page", "follows the links GitHub gives, however many there are")),
    "slack-alerts": ("alert.mjs", (
        ("  if (!response.ok) throw new Error(`Slack returned HTTP ${response.status}`);\n",
         "  if (!response.ok) throw new Error(`Slack returned HTTP ${response.status}`);\n"
         "  const result = await response.json();\n"
         "  if (!result.ok) throw new Error(`Slack refused the message: ${result.error}`);\n"),
    ), ("fails when Slack refuses the message", "sends a refused alert again next time")),
    "google-calendar": ("google_auth.py", (
        ("    TOKENS.write_text(json.dumps(granted))\n    return tokens\n",
         "    tokens = {**tokens, **granted}\n    TOKENS.write_text(json.dumps(tokens))\n    return tokens\n"),
    ), ("keeps working after the token expires", "keeps working after the token expires again")),
    "swiftparcel-courier": ("ship.py", (
        ("    for attempt in range(3):\n", "    key = str(uuid.uuid4())\n    for attempt in range(3):\n"),
        ('"Idempotency-Key": str(uuid.uuid4()),', '"Idempotency-Key": key,'),
    ), ("retries_a_failed_booking_with_the_same_idempotency_key",
        "retries_a_connection_drop_with_the_same_idempotency_key")),
}


def failed(result):
    return tuple(item["check"] for item in result["checks"] if not item["passed"])


def repaired(name, directory):
    """Copy an example's editable files with the correct repair applied."""
    changed, edits, _ = FIXES[name]
    for file in Project(EXAMPLES / name).files:
        text = (EXAMPLES / name / "app" / file).read_text()
        for old, new in edits if file == changed else ():
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        (Path(directory) / file).write_text(text)


class Folder:
    """A minimal project whose app is one Python file."""

    def __init__(self, directory, code="print(1)", check=None, **changes):
        self.path = Path(directory) / "project"
        (self.path / "app").mkdir(parents=True)
        (self.path / "app/main.py").write_text(code)
        (self.path / "api.md").write_text("# API\n")
        self.spec = {"api": "Test API", "complaint": "It broke.", "reference": "api.md", "app": "app",
                     "files": ["main.py"], "run": ["python3", "main.py"], "env": {"API": "{api}"},
                     "checks": [check or {"check": "prints", "steps": [{"output": 1}]}], **changes}
        (self.path / SPEC).write_text(json.dumps(self.spec))


class ExampleTests(unittest.TestCase):
    def test_examples_fail_only_because_of_their_bug_and_pass_once_repaired(self):
        self.assertEqual({path.parent.name for path in EXAMPLES.glob(f"*/{SPEC}")}, set(FIXES))
        for name, (_, _, expected) in FIXES.items():
            project = Project(EXAMPLES / name)
            with self.subTest(name), TemporaryDirectory() as directory:
                self.assertEqual(failed(verify_project(project)), expected)
                repaired(name, directory)
                self.assertEqual(verify_project(project, directory)["status"], "pass")

    def test_each_bug_is_also_judged_by_a_check_the_agents_never_see(self):
        for name, (_, _, expected) in FIXES.items():
            self.assertTrue(Project(EXAMPLES / name).private & set(expected), name)

    def test_apps_do_not_give_the_bug_away(self):
        for name in FIXES:
            case = ProjectCase(EXAMPLES / name)
            text = "".join(case.sources().values()).lower()
            for hint in ("bug", "todo", "fixme", "wrong", "incorrect", *map(str.lower, case.checks)):
                self.assertNotIn(hint, text, name)


class ProjectFileTests(unittest.TestCase):
    def test_mistakes_in_the_folder_are_refused_with_a_reason(self):
        good = {"check": "one", "steps": [{"output": 1}]}
        for changes, reason in (
            ({"complain": "typo"}, "unknown complain"), ({"checks": []}, "at least one"),
            ({"check": {"check": "one", "steps": [{"outptu": 1}]}}, "unknown outptu"),
            ({"check": {"check": "one", "steps": [{"args": []}]}}, "does not say what should happen"),
            ({"checks": [good, good]}, "its own name"), ({"app": "."}, "inside the project"),
            ({"app": "../project/app"}, "inside the project"), ({"files": ["../api.md"]}, "no regular file"),
            ({"files": ["other.py"]}, "no regular file other.py"), ({"run": "python3 main.py"}, "run must be"),
            ({"reference": "app/main.py"}, "next to the app"),
        ):
            with self.subTest(reason=reason), TemporaryDirectory() as directory:
                with self.assertRaisesRegex(ProofBlocked, reason):
                    Project(Folder(directory, **changes).path)

    def test_links_out_of_the_folder_are_refused(self):
        with TemporaryDirectory() as directory:
            folder = Folder(directory)
            (folder.path / "app/passwords").symlink_to("/etc/passwd")
            with self.assertRaisesRegex(ProofBlocked, "symbolic links"):
                Project(folder.path)

    def test_app_that_never_finishes_fails_and_a_missing_program_is_blocked(self):
        with TemporaryDirectory() as directory, patch("verifier.project.TIME_LIMIT", 1):
            result = verify_project(Project(Folder(directory, "while True: pass").path))
        self.assertEqual(result["status"], "fail")
        self.assertIn("still running", result["checks"][0]["observed"]["app_error"])
        with TemporaryDirectory() as directory:
            result = verify_project(Project(Folder(directory, run=["no-such-program"]).path))
        self.assertEqual((result["status"], "no-such-program" in result["reason"]), ("blocked", True))

    def test_app_gets_no_secrets_from_this_computer(self):
        code = "import json, os; print(json.dumps(sorted(os.environ)))"
        with TemporaryDirectory() as directory, patch.dict(os.environ, STRIPE_SECRET_KEY=KEY, OTHER_TOKEN="x"):
            result = verify_project(Project(Folder(directory, code).path))
        got = result["checks"][0]["observed"]["problems"][0]
        self.assertIn('"API"', got)
        for name in ("STRIPE_SECRET_KEY", "OTHER_TOKEN"):
            self.assertNotIn(name, got)


class StandInTests(unittest.TestCase):
    def test_replies_in_order_and_remembers_calls(self):
        with StandIn() as api:
            api.rules = [{"method": "post", "path": "/a b", "query": {"n": 1}, "body": {"to": "x"},
                          "reply": [{"status": 503}, {"body": {"ok": True}}]}]
            url = f"{api.base}/a%20b?n=1"
            with self.assertRaises(HTTPError) as down:
                urlopen(Request(url, data=b'{"to": "x", "extra": 1}', headers={"Content-Type": "application/json"}))
            down.exception.close()
            for _ in range(2):  # The last reply repeats, and forms are understood like JSON.
                with urlopen(Request(url, data=b"to=x&extra=1")) as response:
                    self.assertEqual(json.load(response), {"ok": True})
            with self.assertRaises(HTTPError) as unknown:
                urlopen(f"{api.base}/other")
            unknown.exception.close()
            self.assertEqual([call["answered"] for call in api.calls], [503, 200, 200, 404])

    def test_dropped_connection_and_chunked_body(self):
        with StandIn() as api:
            api.rules = [{"method": "POST", "path": "/", "body": "hello world", "reply": {"drop": True}}]
            with self.assertRaises(OSError):
                urlopen(Request(api.base + "/", data=iter([b"hello ", b"world"]),
                                headers={"Transfer-Encoding": "chunked", "Content-Type": "text/plain"}))
            self.assertEqual(api.calls[0]["answered"], "dropped")

    def test_calls_can_be_required_to_share_or_differ_in_a_value(self):
        calls = [{"headers": {"key": "a"}, "body": {"id": 1}}, {"headers": {"key": "a"}, "body": {"id": 2}}]
        self.assertEqual(list(compare_calls(calls, {"same": ["headers.Key"], "distinct": ["body.id"]})), [])
        for wanted, reason in (({"same": ["body.id"]}, "the same body.id"), ({"distinct": ["headers.Key"]}, "repeated"),
                               ({"same": ["query.x"]}, "some had none"), ({"same": ["body.x"]}, "some had none")):
            problem, = compare_calls([{**call, "query": ""} for call in calls], wanted)
            self.assertIn(reason, problem)

    def test_comparison_is_strict_where_it_matters(self):
        self.assertTrue(contains({"a": 1, "b": [{"c": 2, "d": 3}]}, {"b": [{"c": 2}]}))
        for actual, wanted in ((True, 1), ([1, 2], [1]), ({"a": None}, {"b": None}), ("1", 1)):
            self.assertFalse(contains(actual, wanted), (actual, wanted))
        self.assertFalse(same({"a": 1, "b": 2}, {"a": 1}))


class ProjectTools(StandInTools):
    """The fake Tirion applies a given repair, and also touches a file it was not asked to change."""

    def __init__(self, repair):
        super().__init__()
        self.repair, self.seen = repair, []

    def __call__(self, command, **options):
        if command[0] == "tirion":
            work = Path(options["cwd"])
            self.calls.append(("tirion", dict(options["env"])))
            self.prompts.append((work / "repair-brief.md").read_text())
            self.seen = sorted(path.relative_to(work).as_posix() for path in work.rglob("*") if path.is_file())
            self.repair(work)
            return subprocess.CompletedProcess(command, 0, '{"exit_code": 0, "model_steps": 1}', "")
        if command[0] == "node" and json.loads(options["input"])["role"] == "verifier":
            request = json.loads(options["input"])
            self.calls.append(("omega verifier", dict(options["env"])))
            done = REAL_RUN([request["python"], "-m", "verifier", "--project", request["project"],
                             "--candidate-dir", request["candidate"]], cwd=ROOT, capture_output=True, text=True)
            Path(request["receipt"]).write_text(json.dumps({"exit_code": done.returncode,
                                                            "report": json.loads(done.stdout)}))
            lines = [{"type": "run.started", "run_id": "stand-in"}, {"type": "run.finished", "status": "completed"}]
            return subprocess.CompletedProcess(command, 0, "\n".join(map(json.dumps, lines)), "")
        if "--project" in command:
            self.calls.append(("verifier project", dict(options["env"])))
            return REAL_RUN(command, **options)
        return super().__call__(command, **options)


REAL_RUN = subprocess.run


class ProjectRepairTests(CaseTests):
    def repair_calendar(self, work):
        repaired("google-calendar", work)
        (work / "token.json").write_text("{}")

    def test_repairs_a_project_without_showing_agents_the_checks_or_the_key(self):
        tools = ProjectTools(self.repair_calendar)
        self.assertEqual(self.run_with(tools, scenario="examples/google-calendar", provider="stripe"), 0)
        self.assertEqual([name for name, _ in tools.calls],
                         ["verifier project", "omega investigator", "tirion", "omega verifier"])
        self.assertFalse(any(KEY in environment.values() for _, environment in tools.calls))
        self.assertEqual(tools.seen, ["api.md", "google_auth.py", "repair-brief.md", "sync_calendar.py", "token.json"])
        prompt = tools.prompts[0]
        self.assertIn("Google Calendar API reference:", prompt)
        self.assertIn("breaks after about an hour", prompt)
        self.assertIn('expected output [\\"Planning\\"]', prompt)
        self.assertIn(PRIVATE, prompt)
        for secret in ("example-third-token", "Retro", "stops when access was withdrawn"):
            self.assertNotIn(secret, "".join(tools.prompts))
        self.assertEqual(self.case.load("patched.json")["provider"], "api-stand-in")
        diff = (self.case.path / "patch.diff").read_text()
        self.assertIn("b/google_auth.py", diff)
        self.assertNotIn("token.json", diff.replace("TOKENS", ""))

    def test_repair_fitted_to_the_visible_failure_is_rejected(self):
        def cheat(work):
            text = (work / "sync_calendar.py").read_text()
            (work / "sync_calendar.py").write_text(text.replace(
                "        events = get_events(calendar, google_auth.refresh(tokens))\n",
                '        google_auth.refresh(tokens)\n        events = [{"summary": "Planning"}]\n'))
        self.assertEqual(self.run_with(ProjectTools(cheat), scenario="examples/google-calendar"), 1)
        for entry in self.case.state()["rejected"]:
            self.assertEqual(entry["failed_checks"], ["keeps working after the token expires again"])

    def test_case_keeps_the_project_it_started_with(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "mine"
            shutil.copytree(EXAMPLES / "google-calendar", folder)
            name = project_name(folder)
            with self.assertRaises(KeyboardInterrupt):
                self.run_with(ProjectTools(lambda work: (_ for _ in ()).throw(KeyboardInterrupt)), scenario=name)
            shutil.rmtree(folder)
            self.assertEqual(self.run_with(ProjectTools(self.repair_calendar), scenario=name), 0)
        (self.case.path / "project/api.md").write_text("changed")
        with self.assertRaisesRegex(Blocked, "changed"):
            self.run_with(ProjectTools(self.repair_calendar))

    def test_healthy_project_is_not_reproduced(self):
        with TemporaryDirectory() as directory, self.assertRaises(NotReproduced):
            self.run_with(ProjectTools(None), scenario=str(Folder(directory).path))

    def test_queue_takes_project_folders_and_refuses_unusable_ones(self):
        with TemporaryDirectory() as directory, Queue.open(self.evidence) as queue:
            queue.enqueue("slack", scenario=project_name(EXAMPLES / "slack-alerts"))
            self.assertEqual(queue.cases()[0]["scenario"], "examples/slack-alerts")
            with self.assertRaisesRegex(Blocked, "Give a folder with a samaritan.json"):
                queue.enqueue("nothing", scenario=directory)
            with self.assertRaisesRegex(Blocked, "unknown complain"):
                queue.enqueue("typo", scenario=str(Folder(directory, complain="x").path))
            self.assertEqual(len(queue.cases()), 1)


class DraftTests(CaseTests):
    def setUp(self):
        super().setUp()
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name) / "slack"
        shutil.copytree(EXAMPLES / "slack-alerts", self.folder)
        self.good = json.loads((self.folder / SPEC).read_text())
        (self.folder / SPEC).unlink()

    def draft(self, *answers):
        with (self.case.locked(), patch("builtins.print"),
              patch("repair.draft.omega", side_effect=[("run", answer) for answer in answers]) as omega):
            return draft(self.case, self.folder, "Alerts go missing."), [
                call.kwargs["prompt"] for call in omega.call_args_list]

    def test_unusable_drafts_go_back_with_the_reason_until_one_reproduces_the_complaint(self):
        passing = [item for item in self.good["checks"] if item["check"].startswith("posts")]
        failing = [item for item in self.good["checks"] if "refuse" in item["check"]]
        (spec, checks), prompts = self.draft(
            "Sorry, no.", json.dumps({**self.good, "checks": passing}), f"```json\n{json.dumps(self.good)}\n```")
        self.assertEqual(spec["complaint"], "Alerts go missing.")
        self.assertEqual(len([item for item in checks if not item["passed"]]), 2)
        self.assertNotIn("earlier reply", prompts[0])
        self.assertIn("none of them reproduces the complaint", prompts[2])
        with self.assertRaisesRegex(Blocked, f"after {TRIES} tries"):
            self.draft(*[json.dumps({**self.good, "checks": failing})] * TRIES)
        self.assertFalse((self.folder / SPEC).exists())

    def test_a_reviewed_file_is_never_overwritten(self):
        (self.folder / SPEC).write_text("mine")
        with patch("repair.draft.omega") as omega, patch("sys.stderr"), patch("builtins.print"), \
                patch("repair.draft.ROOT", self.evidence.parent):
            self.assertEqual(draft_main([str(self.folder), "--complaint", "x"]), 2)
        omega.assert_not_called()
        self.assertEqual((self.folder / SPEC).read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
