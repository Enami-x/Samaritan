import io
import json
import os
import signal
import subprocess
import sys
import threading
import time
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.queue import Queue
from repair.report import run_report
from repair.unattended import FULL, MIXED, REHEARSAL, UNAPPROVED, Plan, Supervisor, preflight
from repair.scenarios import SCENARIOS
from repair.workers import ROOT


NODE = f"""#!{sys.executable}
import json, subprocess, sys
from pathlib import Path
request = json.load(sys.stdin)
def log(**fields): print(json.dumps(fields), flush=True)
log(type="run.started", run_id="stand-in")
if not (Path(request["installation"]) / "package.json").is_file():
    log(type="run.finished", status="failed", error="Omega is unavailable.")
    sys.exit(1)
if request["role"] == "verifier":
    done = subprocess.run([request["python"], "-m", "verifier", "--provider", "offline", "--candidate-dir",
                           request["candidate"]], cwd={str(ROOT)!r}, env={{}}, capture_output=True, text=True)
    Path(request["receipt"]).write_text(json.dumps({{"exit_code": done.returncode, "report": json.loads(done.stdout)}}))
log(type="run.finished", status="completed", output="done")
"""
TIRION = f"""#!{sys.executable}
import json, sys, time
from pathlib import Path
sys.path.insert(0, {str(ROOT)!r})
from repair.scenarios import SCENARIOS
time.sleep(1.5)
for name, text in SCENARIOS["healthy-app"].sources().items():
    Path(name).write_text(text)
print(json.dumps({{"exit_code": 0, "model_steps": 1}}))
"""


CLI = ("import sys; from pathlib import Path; import repair.unattended as run; "
       "run.HOME = Path(sys.argv[1]); sys.exit(run.main(sys.argv[2:]))")


def kill_like_a_closing_app(shell):
    """Kill the shell's process group and every descendant, which is how the Claude app closes its terminal."""
    listed = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid="], capture_output=True, text=True).stdout
    table, doomed = [tuple(map(int, line.split())) for line in listed.splitlines()], [shell]
    for parent in doomed:
        doomed += [pid for pid, ppid, _ in table if ppid == parent]
    doomed += [pid for pid, _, group in table if group == shell and pid not in doomed]
    for sig in (signal.SIGHUP, signal.SIGKILL):
        for pid in doomed:
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                pass


class UnattendedRunTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def install_tools(self):
        tools = self.root / "bin"
        tools.mkdir()
        (tools / "package.json").write_text("{}")
        for name, text in (("omega", "#!/bin/sh\n"), ("node", NODE), ("tirion", TIRION)):
            (tools / name).write_text(text)
            (tools / name).chmod(0o700)
        # No test may send an email, even on a computer that is set up to send them.
        return {**os.environ, "SAMARITAN_EMAIL_TO": "", "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"}

    def test_run_outlives_its_terminal_and_status_tells_when_it_dies(self):
        environment, home = self.install_tools(), self.root / "home"

        def cli(*arguments):
            return subprocess.run([sys.executable, "-c", CLI, str(home), *arguments], cwd=ROOT, env=environment,
                                  capture_output=True, text=True, timeout=60)

        def wait_for(text):
            deadline = time.time() + 40
            while text not in (status := cli("--status").stdout) and time.time() < deadline:
                time.sleep(0.5)
            self.assertIn(text, status)
            return status

        started = self.root / "started"
        shell = subprocess.Popen(
            ["/bin/sh", "-c", '"$0" -c "$1" "$2" --rehearsal > "$3" 2>&1; echo "exit $?" >> "$3"; sleep 60',
             sys.executable, CLI, str(home), str(started)], cwd=ROOT, env=environment, start_new_session=True)
        deadline = time.time() + 30
        while time.time() < deadline and not (started.is_file() and "exit" in started.read_text()):
            time.sleep(0.2)
        self.assertIn("exit 0", started.read_text())
        kill_like_a_closing_app(shell.pid)
        shell.wait()
        run = (home / "latest").resolve()
        pid = json.loads((run / "plan.json").read_text())["pid"]
        time.sleep(2)
        self.assertIn("# Unattended run: RUNNING", cli("--status").stdout)
        self.assertEqual(cli("--rehearsal").returncode, 2)

        self.assertEqual(cli("--stop").returncode, 0)
        self.assertIn("The run was stopped before its planned end.", wait_for("# Unattended run: FAILED"))
        self.assertEqual(cli("--stop").returncode, 2)

        self.assertEqual(cli("--rehearsal").returncode, 0)
        run = (home / "latest").resolve()
        pid = json.loads((run / "plan.json").read_text())["pid"]
        worker, deadline = None, time.time() + 30
        while worker is None and time.time() < deadline:  # The worker is its own process and may still be starting.
            with Queue.open(run) as queue:
                worker = next((event["pid"] for event in queue.events() if event["event"] == "worker_started"), None)
        os.kill(pid, signal.SIGKILL)
        os.kill(worker, signal.SIGKILL)
        self.assertIn("The run died before its planned end", wait_for("# Unattended run: STOPPED"))

    def test_run_survives_a_killed_worker_and_an_outage_with_nobody_helping(self):
        environment = self.install_tools()
        plan = Plan("test", minutes=34, required_minutes=33, outage=(15, 20), kill="01-double-fulfillment",
                    arrivals=((0, "double-fulfillment"), (0, UNAPPROVED), (0, "healthy-app"), (15.2, "crash-on-payment")))
        run = self.root / "run"
        run.mkdir()
        output = io.StringIO()
        with patch.dict(os.environ, environment), redirect_stdout(output):
            passed = Supervisor(plan, run, minute=1, retry_base=1, heartbeat=1, restart_delay=0.5).run(threading.Event())
        report = (run / "report.md").read_text(encoding="utf-8")
        self.assertTrue(passed, report + output.getvalue())
        self.assertIn("# Unattended run: PASSED", report)
        self.assertNotIn("supervisor_error", output.getvalue())
        self.assertIn("digest_written", output.getvalue())
        self.assertIn(b"Subject: Samaritan run passed", (run / "digest.eml").read_bytes())
        with Queue.open(run) as queue:
            self.assertEqual([(row["status"], row["blocker"]) for row in queue.cases()], [
                ("solved", None), ("blocked", "approval"), ("blocked", "not_reproduced"), ("solved", None)])
            self.assertEqual(queue.cases()[0]["attempts"], 2)
            names = [event["event"] for event in queue.events()]
            self.assertEqual(names.count("worker_restarted"), 1)
            self.assertIn("retry_scheduled", names)
        log = (run / "01-double-fulfillment/restart.jsonl").read_text()
        self.assertEqual(log.count('"checkpoint_saved", "stage": "baseline"'), 1)
        self.assertEqual(log.count('"checkpoint_saved", "stage": "investigation"'), 1)

    def test_plans_are_long_enough_and_cover_every_scenario(self):
        self.assertGreaterEqual(FULL.required_minutes, 360)
        examples = {f"examples/{path.parent.name}" for path in ROOT.glob("examples/*/samaritan.json")}
        self.assertEqual({case["scenario"] for case in MIXED.cases().values() if case["project"]}, examples)
        for plan in (FULL, REHEARSAL, MIXED):
            cases = plan.cases()
            if plan is not MIXED:
                self.assertEqual({case["scenario"] for case in cases.values()}, set(SCENARIOS))
            self.assertTrue(any(case["requires_approval"] for case in cases.values()))
            self.assertLess(max(case["minute"] for case in cases.values()), plan.minutes - 5)
            start, end = plan.outage
            self.assertTrue(any(start < case["minute"] < end for case in cases.values()))

    def test_long_run_refuses_battery_power(self):
        with (patch("repair.unattended.output_of", return_value="Now drawing from 'Battery Power'"),
              patch("repair.unattended.shutil.which", return_value="/bin/tool")):
            self.assertEqual(len(preflight(FULL)[0]), 1)
            self.assertEqual(preflight(REHEARSAL)[0], [])
            self.assertEqual(preflight(FULL, allow_battery=True)[0], [])


class RunReportTests(unittest.TestCase):
    """The report must be able to fail: start from a passing run and break one requirement at a time."""

    START = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def judge(self, *, minutes=360, silent=(), extra=(), status="solved", recovered=True, retried=True,
              finished=True, running=True):
        def at(minute):
            return (self.START + timedelta(minutes=minute)).isoformat(timespec="milliseconds")

        plan = {"name": "test", "started_at": at(0), "minutes": 360, "required_minutes": 360, "minute_seconds": 60,
                "max_heartbeat_gap_seconds": 300, "kill": "one",
                "cases": {"one": {"minute": 0, "scenario": "double-fulfillment", "expected": "solved"}}}
        events = [(minute, None, "heartbeat", {}) for minute in range(minutes) if minute not in silent]
        events += [(10, None, "planned_fault", {"fault": "worker_killed"}),
                   (20, None, "planned_fault", {"fault": "omega_outage_started"}),
                   (30, None, "planned_fault", {"fault": "omega_outage_ended"}), *extra]
        events += [(11, "one", "recovered", {})] if recovered else []
        events += [(21, "one", "retry_scheduled", {})] if retried else []
        events += [(minutes, None, "run_finished", {"early": minutes < 360})] if finished else []
        with TemporaryDirectory() as directory, Queue.open(Path(directory) / "run") as queue:
            queue.enqueue("one")
            queue.claim()
            queue.finish("one", status)
            with queue.db:
                queue.db.executemany("INSERT INTO events (at, case_id, event, detail) VALUES (?, ?, ?, ?)", [
                    (at(minute), case, event, json.dumps(detail)) for minute, case, event, detail in events])
                if not finished:  # The queue's own events carry today's date and would come last.
                    queue.db.execute("DELETE FROM events WHERE at > ?", (at(minutes),))
                    queue.db.execute("UPDATE events SET seq = -seq WHERE event != 'heartbeat'")
            return run_report(queue, plan, running=running)

    def test_complete_run_passes(self):
        text, passed = self.judge()
        self.assertTrue(passed, text)

    def test_dead_run_is_stopped_and_claims_only_the_time_it_recorded(self):
        text, passed = self.judge(minutes=256, finished=False, running=False)
        self.assertFalse(passed)
        self.assertIn("# Unattended run: STOPPED", text)
        self.assertIn("| Ran for 4h 15m; at least 6h 00m is required | NOT MET |", text)

    def test_running_report_already_shows_what_cannot_be_met_any_more(self):
        text, passed = self.judge(finished=False, status="failed")
        self.assertFalse(passed)
        self.assertIn("# Unattended run: RUNNING", text)
        self.assertIn("| Cases that ended as expected: 0 of 1 | NOT MET |", text)
        self.assertIn("Longest gap", next(line for line in text.splitlines() if "NOT MET" in line))

    def test_each_broken_requirement_fails_the_run(self):
        for label, change, message in (
            ("short", {"minutes": 359}, "Ran for 5h 59m"),
            ("silent", {"silent": range(100, 106)}, "Longest gap between worker heartbeats: 7m 00s, 1h 39m in"),
            ("human", {"extra": [(50, "one", "approved", {})]}, "Human actions during the run: 1"),
            ("unsolved", {"status": "failed"}, "Cases that ended as expected: 0 of 1"),
            ("lost", {"recovered": False}, "not recovered yet"),
            ("no outage effect", {"retried": False}, "cases it hit and retried: 0"),
        ):
            with self.subTest(label):
                text, passed = self.judge(**change)
                self.assertFalse(passed)
                self.assertEqual(text.count("NOT MET"), 1, text)
                self.assertIn(message, next(line for line in text.splitlines() if "NOT MET" in line))
