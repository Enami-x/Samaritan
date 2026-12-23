import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.report import morning_report, run_report
from repair.queue import Queue
from repair.scenarios import SCENARIOS
from repair.state import Blocked, Case, Retryable, STAGES
from repair.unattended import main as unattended_main
from repair.workers import ROOT
from repair.workflow import MAX_REPAIRS, run_case


KEY = "sk_test_NotAnActualKey"
REAL_RUN = subprocess.run


class StandInTools:
    """Answers each child process: agents are faked, and Stripe is the offline double under Stripe's name."""

    def __init__(self, sandbox_verdict=None, wrong_fixes=0):
        self.sandbox_verdict, self.wrong_fixes, self.calls, self.prompts = sandbox_verdict, wrong_fixes, [], []

    def __call__(self, command, **options):
        environment = options.get("env")
        environment = dict(os.environ if environment is None else environment)
        if command[0] == "tirion":
            self.calls.append(("tirion", environment))
            self.prompts.append((Path(options["cwd"]) / "repair-brief.md").read_text())
            fix = "fulfills-declined" if self.wrong_fixes > 0 else "healthy-app"
            self.wrong_fixes -= 1
            for name, text in SCENARIOS[fix].sources().items():
                (Path(options["cwd"]) / name).write_text(text)
            return subprocess.CompletedProcess(command, 0, '{"exit_code": 0, "model_steps": 1}', "")
        if command[0] == "node":
            request = json.loads(options["input"])
            self.calls.append((f"omega {request['role']}", environment))
            if request["role"] == "investigator":
                self.prompts.append(request["input"])
            if request["role"] == "verifier":
                done = self.verify("offline", request["candidate"])
                Path(request["receipt"]).write_text(
                    json.dumps({"exit_code": done.returncode, "report": json.loads(done.stdout)}))
            lines = [{"type": "run.started", "run_id": "stand-in"},
                     {"type": "run.finished", "status": "completed", "output": "brief"}]
            return subprocess.CompletedProcess(command, 0, "\n".join(map(json.dumps, lines)), "")
        provider = command[command.index("--provider") + 1]
        directory = Path(command[command.index("--candidate-dir") + 1])
        self.calls.append((f"verifier {provider} {directory.name}", environment))
        if provider == "stripe" and directory.name == "candidate" and self.sandbox_verdict == "blocked":
            return subprocess.CompletedProcess(
                command, 2, '{"provider": "stripe-sandbox", "status": "blocked", "reason": "Cannot reach Stripe."}', "")
        if provider == "stripe" and directory.name == "candidate" and self.sandbox_verdict == "crash":
            return subprocess.CompletedProcess(command, 1, "", "Traceback (most recent call last):")
        if provider == "stripe" and directory.name == "candidate" and self.sandbox_verdict == "fail":
            directory = directory.parent / "source"
        done = self.verify("offline", directory)
        if provider == "stripe":
            done.stdout = done.stdout.replace("offline-test-double", "stripe-sandbox")
        return done

    @staticmethod
    def verify(provider, directory):
        return REAL_RUN([sys.executable, "-m", "verifier", "--provider", provider, "--candidate-dir", str(directory)],
                        cwd=ROOT, env={}, capture_output=True, text=True)


class CaseTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.evidence = Path(directory.name) / "evidence"
        self.case = Case(self.evidence, "one")

    def run_with(self, tools, **options):
        with (self.case.locked(), patch.dict(os.environ, STRIPE_SECRET_KEY=KEY), redirect_stdout(io.StringIO()),
              patch("repair.workers.shutil.which", return_value="/bin/omega"),
              patch("repair.workers.subprocess.run", side_effect=tools)):
            return run_case(self.case, **options)


class SandboxStageTests(CaseTests):
    def test_only_the_stripe_verifier_gets_the_key_and_no_file_keeps_it(self):
        tools = StandInTools()
        self.assertEqual(self.run_with(tools, provider="stripe"), 0)
        self.assertEqual([name for name, _ in tools.calls], [
            "verifier stripe source", "omega investigator", "tirion", "omega verifier", "verifier stripe candidate"])
        for name, environment in tools.calls:
            self.assertEqual(KEY in environment.values(), name.startswith("verifier stripe"), name)
        self.assertEqual(tuple(self.case.state()["completed"]), STAGES)
        for path in self.evidence.rglob("*"):
            if path.is_file():
                self.assertNotIn(KEY.encode(), path.read_bytes(), path.name)

    def test_offline_case_never_touches_the_key_or_the_sandbox_stage(self):
        tools = StandInTools()
        self.assertEqual(self.run_with(tools), 0)
        self.assertFalse(any(KEY in environment.values() for _, environment in tools.calls))
        self.assertEqual(tuple(self.case.state()["completed"]), STAGES[:-1])
        with self.assertRaisesRegex(Blocked, "started with the offline provider"):
            self.run_with(tools, provider="stripe")

    def test_fix_that_fails_against_stripe_is_not_solved(self):
        self.assertEqual(self.run_with(StandInTools("fail"), provider="stripe"), 1)
        state = self.case.state()
        self.assertEqual(state["completed"]["verification"]["status"], "pass")
        self.assertEqual([entry["report"] for entry in state["rejected"]], ["sandbox.json"] * 2)

    def test_stripe_outage_is_retried_without_repeating_the_repair(self):
        for trouble, reason in (("blocked", "Cannot reach Stripe."), ("crash", "no verdict: it exited 1.")):
            with self.subTest(trouble), self.assertRaisesRegex(Retryable, reason):
                self.run_with(StandInTools(trouble), provider="stripe")
        tools = StandInTools()
        self.assertEqual(self.run_with(tools), 0)
        self.assertEqual([name for name, _ in tools.calls], ["verifier stripe candidate"])


class RejectedFixTests(CaseTests):
    """The verifier's findings go back to the agents, a limited number of times."""

    def test_rejected_fix_is_redone_knowing_why(self):
        tools = StandInTools(wrong_fixes=1)
        self.assertEqual(self.run_with(tools, scenario="double-fulfillment"), 0)
        first_brief, first_task, second_brief, second_task = tools.prompts
        for text in (first_brief, first_task):
            self.assertNotIn("rejected", text)
        for text in (second_brief, second_task):
            self.assertEqual(text.count("An earlier fix was rejected"), 1)
            self.assertIn((self.case.path / "attempt-1/patch.diff").read_text(), text)
            self.assertIn('"check": "app.rejects_invalid_events"', text)
            self.assertNotIn("double-fulfillment", text)
        entry, = self.case.state()["rejected"]
        self.assertIn("app.rejects_invalid_events", entry["failed_checks"])
        self.assertEqual(self.case.load("attempt-1/patched.json")["status"], "fail")
        self.assertEqual(self.case.load("patched.json")["status"], "pass")

    def test_agents_do_not_get_endless_tries(self):
        tools = StandInTools(wrong_fixes=99)
        self.assertEqual(self.run_with(tools, scenario="double-fulfillment"), 1)
        self.assertEqual([name for name, _ in tools.calls].count("tirion"), MAX_REPAIRS)
        self.assertEqual(tools.prompts[-1].count("An earlier fix was rejected"), MAX_REPAIRS - 1)
        self.assertEqual(self.case.load("patched.json")["status"], "fail")

    def test_crash_while_setting_a_fix_aside_is_recovered(self):
        real, moved = os.replace, []

        def crash_on_third_move(source, target):
            if "attempt-1" in str(target):
                moved.append(target)
                if len(moved) == 3:
                    raise KeyboardInterrupt
            real(source, target)

        with self.assertRaises(KeyboardInterrupt), patch("repair.workflow.os.replace", crash_on_third_move):
            self.run_with(StandInTools(wrong_fixes=1), scenario="double-fulfillment")
        self.assertNotIn("rejected", self.case.state())
        tools = StandInTools()
        self.assertEqual(self.run_with(tools), 0)
        self.assertEqual([name for name, _ in tools.calls][:2], ["omega investigator", "tirion"])
        self.assertTrue((self.case.path / "attempt-1/candidate/order_app.py").is_file())
        self.assertEqual(len(self.case.state()["rejected"]), 1)


class SandboxReportTests(unittest.TestCase):
    def test_stripe_run_requires_stripe_evidence_for_every_repair(self):
        plan = {"name": "test", "provider": "stripe", "started_at": "2026-01-01T00:00:00.000+00:00", "minutes": 1,
                "required_minutes": 1, "minute_seconds": 60, "max_heartbeat_gap_seconds": 300, "kill": "one",
                "cases": {"one": {"minute": 0, "scenario": "double-fulfillment", "expected": "solved"}}}
        with TemporaryDirectory() as directory, Queue.open(Path(directory) / "run") as queue:
            queue.enqueue("one")
            case = Case(queue.evidence, "one")
            for provider, expected in (("offline-test-double", "0 of 1"), ("stripe-sandbox", "1 of 1")):
                case.json("baseline.json", {"provider": "stripe-sandbox", "status": "fail"})
                case.json("sandbox.json", {"provider": provider, "status": "pass"})
                self.assertIn(f"against Stripe's sandbox: {expected}", run_report(queue, plan)[0])
            self.assertIn("Candidate against Stripe:", morning_report(queue))

    def test_unattended_run_does_not_start_when_stripe_is_not_usable(self):
        errors = io.StringIO()
        with (patch("repair.unattended.preflight", return_value=([], [])), redirect_stderr(errors),
              patch("repair.unattended.Supervisor") as supervisor, patch.dict(os.environ, STRIPE_SECRET_KEY="")):
            self.assertEqual(unattended_main(["--provider", "stripe"]), 2)
        supervisor.assert_not_called()
        self.assertIn("Set STRIPE_SECRET_KEY", errors.getvalue())
