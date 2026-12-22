import io
import json
import os
import sys
import threading
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.queue import Queue
from repair.report import run_report
from repair.unattended import FULL, REHEARSAL, UNAPPROVED, Plan, Supervisor, preflight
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


class UnattendedRunTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_run_survives_a_killed_worker_and_an_outage_with_nobody_helping(self):
        tools = self.root / "bin"
        tools.mkdir()
        (tools / "package.json").write_text("{}")
        for name, text in (("omega", "#!/bin/sh\n"), ("node", NODE), ("tirion", TIRION)):
            (tools / name).write_text(text)
            (tools / name).chmod(0o700)
        plan = Plan("test", minutes=34, required_minutes=33, outage=(15, 20), kill="01-double-fulfillment",
                    arrivals=((0, "double-fulfillment"), (0, UNAPPROVED), (0, "healthy-app"), (15.2, "crash-on-payment")))
        run = self.root / "run"
        run.mkdir()
        output = io.StringIO()
        with patch.dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ['PATH']}"), redirect_stdout(output):
            passed = Supervisor(plan, run, minute=1, retry_base=1, heartbeat=1, restart_delay=0.5).run(threading.Event())
        report = (run / "report.md").read_text(encoding="utf-8")
        self.assertTrue(passed, report + output.getvalue())
        self.assertIn("# Unattended run: PASSED", report)
        self.assertNotIn("supervisor_error", output.getvalue())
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
        for plan in (FULL, REHEARSAL):
            cases = plan.cases()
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

    def judge(self, *, minutes=360, silent=(), extra=(), status="solved", recovered=True, retried=True):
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
        events.append((minutes, None, "run_finished", {"early": minutes < 360}))
        with TemporaryDirectory() as directory, Queue.open(Path(directory) / "run") as queue:
            queue.enqueue("one")
            queue.claim()
            queue.finish("one", status)
            with queue.db:
                queue.db.executemany("INSERT INTO events (at, case_id, event, detail) VALUES (?, ?, ?, ?)", [
                    (at(minute), case, event, json.dumps(detail)) for minute, case, event, detail in events])
            return run_report(queue, plan)

    def test_complete_run_passes(self):
        text, passed = self.judge()
        self.assertTrue(passed, text)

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
