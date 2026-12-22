import io
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.__main__ import main
from repair.queue import APPROVAL_REASON, MAX_ATTEMPTS, RETRY_STEPS, Queue, process_case, work
from repair.report import morning_report
from repair.state import Blocked, Case, NotReproduced, Retryable
from repair.workers import ROOT


# A real worker process whose repair stage is one call to whichever `tirion` is on PATH.
TIRION_ONLY_WORKER = """
import sys
from pathlib import Path
from unittest.mock import patch
from repair.queue import Queue, run_worker
from repair.workers import repair_with_tirion

evidence = Path(sys.argv[1])

def run_case(case, scenario, provider):
    repair_with_tirion(case, evidence)
    return 0

with Queue.open(evidence) as queue, patch("repair.queue.run_case", run_case):
    run_worker(queue, drain=True)
"""


class QueueTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.evidence = Path(directory.name) / "evidence"

    def consume(self, queue):
        with redirect_stdout(io.StringIO()):
            work(queue, threading.Event(), drain=True)

    def test_blocks_without_approval_and_continues_in_fifo_order(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("no-approval", requires_approval=True)
            queue.enqueue("needs-repair")
            with patch("repair.queue.run_case", return_value=0) as run:
                self.consume(queue)
            self.assertEqual([call.args[0].id for call in run.call_args_list], ["needs-repair"])
            self.assertEqual([(row["case_id"], row["status"]) for row in queue.cases()],
                             [("no-approval", "blocked"), ("needs-repair", "solved")])
            events = list(queue.events())
            self.assertEqual([item["case"] for item in events if item["event"] == "claimed"],
                             ["no-approval", "needs-repair"])
            blocked = next(item for item in events if item.get("blocker") == "approval")
            self.assertEqual(blocked["reason"], APPROVAL_REASON)
            self.assertTrue(all(item["at"].endswith("+00:00") for item in events))
            self.assertIn("queue approve no-approval", morning_report(queue))

    def test_approval_is_required_to_requeue_same_case(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("needs-approval", requires_approval=True)
            self.consume(queue)
            with self.assertRaises(Blocked):
                queue.requeue("needs-approval")
            queue.requeue("needs-approval", approve=True)
            with patch("repair.queue.run_case", return_value=1):
                self.consume(queue)
            row, = queue.cases()
            self.assertEqual(row["status"], "failed")
            self.assertEqual(row["attempts"], 2)
            self.assertIsNone(row["reason"])

    def test_new_worker_recovers_running_case_without_reenqueuing(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("interrupted")
            queue.claim()
        with Queue.open(self.evidence) as queue, patch("repair.queue.run_case", return_value=0) as run:
            self.consume(queue)
            self.assertEqual(run.call_args.args[0].id, "interrupted")
            row, = queue.cases()
            self.assertEqual((row["attempts"], row["status"]), (2, "solved"))
            self.assertEqual([entry["case"] for entry in queue.events() if entry["event"] == "recovered"],
                             ["interrupted"])

    def test_live_worker_picks_up_case_enqueued_while_idle(self):
        stop = threading.Event()
        idle = threading.Event()
        errors = []
        wait = stop.wait

        def wait_while_idle(seconds):
            idle.set()
            return wait(seconds)

        def serve():
            try:
                with Queue.open(self.evidence) as queue:
                    work(queue, stop, poll_seconds=0.01)
            except Exception as exc:
                errors.append(exc)

        def run(_case, scenario, provider):
            stop.set()
            return 0

        with (patch.object(stop, "wait", side_effect=wait_while_idle),
              patch("repair.queue.run_case", side_effect=run), redirect_stdout(io.StringIO())):
            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            try:
                self.assertTrue(idle.wait(3))
                with Queue.open(self.evidence) as queue:
                    queue.enqueue("arrived-later")
                worker.join(3)
                self.assertFalse(worker.is_alive())
            finally:
                stop.set()
                worker.join(3)
        self.assertEqual(errors, [])
        with Queue.open(self.evidence) as queue:
            row, = queue.cases()
            self.assertEqual(row["status"], "solved")

    def test_runtime_blocker_has_action_and_retry_preserves_case(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("no-auth")
            with patch("repair.queue.run_case", side_effect=Blocked("OAuth login is missing.")):
                self.consume(queue)
            report = morning_report(queue)
            self.assertIn("OAuth login is missing.", report)
            self.assertIn("queue retry no-auth", report)
            queue.requeue("no-auth")
            self.assertEqual(queue.cases()[0]["status"], "queued")

    def test_unexpected_error_blocks_one_case_and_the_worker_continues(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("explodes")
            queue.enqueue("next")
            with patch("repair.queue.run_case", side_effect=[TypeError("odd"), 0]):
                self.consume(queue)
            self.assertEqual([(row["status"], row["reason"]) for row in queue.cases()],
                             [("blocked", "Unexpected TypeError: odd"), ("solved", None)])

    def test_temporary_failure_waits_its_turn_then_gives_up_after_the_last_retry(self):
        with Queue.open(self.evidence) as queue, redirect_stdout(io.StringIO()):
            queue.enqueue("flaky")
            queue.enqueue("other")
            with patch("repair.queue.run_case", side_effect=Retryable("Omega is down.")):
                self.assertEqual(process_case(queue, queue.claim()[0], retry_base=3600)["event"], "retry_scheduled")
                self.assertEqual(queue.claim()[0]["case_id"], "other")
                self.assertIsNone(queue.claim())
                self.assertIn("Retrying automatically after", morning_report(queue))
                for _ in RETRY_STEPS[1:]:
                    with queue.db:
                        queue.db.execute("UPDATE jobs SET retry_at = '2000' WHERE case_id = 'flaky'")
                    self.assertEqual(process_case(queue, queue.claim()[0], retry_base=3600)["event"], "retry_scheduled")
                with queue.db:
                    queue.db.execute("UPDATE jobs SET retry_at = '2000' WHERE case_id = 'flaky'")
                last = process_case(queue, queue.claim()[0], retry_base=3600)
            self.assertEqual((last["event"], last["status"], last["blocker"]), ("finished", "blocked", "repair"))
            queue.requeue("flaky")
            self.assertEqual((queue.cases()[0]["retries"], queue.cases()[0]["retry_at"]), (0, None))

    def test_drain_leaves_temporary_failures_to_a_human(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("flaky")
            with patch("repair.queue.run_case", side_effect=Retryable("Omega is down.")):
                self.consume(queue)
            self.assertEqual((queue.cases()[0]["status"], queue.cases()[0]["retries"]), ("blocked", 0))

    def test_healthy_app_is_reported_as_not_reproduced(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("healthy", scenario="healthy-app")
            with patch("repair.queue.run_case", side_effect=NotReproduced("Nothing failed.")) as run:
                self.consume(queue)
            self.assertEqual(run.call_args.kwargs, {"scenario": "healthy-app", "provider": "offline"})
            self.assertEqual(queue.cases()[0]["blocker"], "not_reproduced")
            self.assertIn("ask the customer for an example", morning_report(queue))

    def test_case_that_keeps_stopping_the_worker_is_abandoned(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("poison")
            for _ in range(MAX_ATTEMPTS - 1):
                queue.claim()
                self.assertEqual(queue.recover()[0]["event"], "recovered")
            queue.claim()
            self.assertEqual(queue.recover()[0]["event"], "abandoned")
            self.assertEqual(queue.cases()[0]["status"], "blocked")

    def test_queue_from_before_scenarios_is_upgraded_in_place(self):
        (self.evidence / ".queue").mkdir(parents=True)
        db = sqlite3.connect(self.evidence / ".queue/cases.sqlite3")
        db.execute("CREATE TABLE jobs (seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL UNIQUE, status TEXT NOT NULL, "
                   "approved INTEGER NOT NULL, enqueued_at TEXT NOT NULL, updated_at TEXT NOT NULL, "
                   "attempts INTEGER NOT NULL DEFAULT 0, blocker TEXT, reason TEXT)")
        db.execute("INSERT INTO jobs (case_id, status, approved, enqueued_at, updated_at) "
                   "VALUES ('old', 'queued', 1, '2026', '2026')")
        db.commit()
        db.close()
        with Queue.open(self.evidence) as queue:
            row = queue.claim()[0]
            self.assertEqual((row["case_id"], row["scenario"], row["retries"]), ("old", "wrong-event-name", 0))

    def test_duplicate_intake_and_direct_approval_bypass_are_rejected(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("no-approval", requires_approval=True)
            with self.assertRaises(Blocked):
                queue.enqueue("no-approval")
        with (patch("repair.__main__.ROOT", self.evidence.parent),
              patch("repair.__main__.run_case") as run, patch("sys.stderr", new=io.StringIO())):
            self.assertEqual(main(["--case", "no-approval"]), 2)
            run.assert_not_called()

    def test_report_lists_saved_proof_and_patch(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("demo")
            queue.claim()
            queue.finish("demo", "solved")
            case = Case(self.evidence, "demo")
            with case.locked():
                checks = [{"check": str(number), "passed": number != 0} for number in range(6)]
                evidence = {"provider": "offline-test-double", "results": [{"status": "fail", "checks": checks}]}
                case.json("baseline.json", evidence)
                checks[0]["passed"] = True
                evidence["results"][0]["status"] = "pass"
                case.json("patched.json", evidence)
                case.text("patch.diff", "demo")
            report = morning_report(queue)
            self.assertIn("5/6 (offline-test-double); failed: 0", report)
            self.assertIn("6/6 (offline-test-double)", report)
            self.assertIn("evidence/demo/patch.diff", report)

    def test_only_one_worker_can_recover_or_claim_jobs(self):
        with Queue.open(self.evidence) as first, Queue.open(self.evidence) as second:
            with first.worker_lock(), self.assertRaises(Blocked):
                self.consume(second)
        self.assertFalse((self.evidence / "morning-report.md").exists())

    def test_worker_writes_the_morning_report_when_it_stops(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("no-approval", requires_approval=True)
            queue.enqueue("needs-repair")
            with patch("repair.queue.run_case", return_value=0):
                self.consume(queue)
            report = (self.evidence / "morning-report.md").read_text(encoding="utf-8")
            self.assertIn("# Samaritan morning report", report)
            self.assertIn("1 solved · 0 failed · 1 blocked", report)
            self.assertIn("queue approve no-approval", report)
            events = list(queue.events())
            self.assertEqual([item["event"] for item in events[-2:]], ["worker_stopped", "report_written"])
            self.assertEqual(events[-1]["path"], "evidence/morning-report.md")

    def test_morning_report_is_written_even_if_the_worker_crashes(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("explodes")
            with patch("repair.queue.process_case", side_effect=RuntimeError("unexpected")):
                with self.assertRaises(RuntimeError):
                    self.consume(queue)
            report = (self.evidence / "morning-report.md").read_text(encoding="utf-8")
            self.assertIn("## explodes — running", report)

    def test_terminal_ctrl_c_finishes_the_current_case_then_stops(self):
        tirion = self.evidence.parent / "bin/tirion"
        tirion.parent.mkdir()
        tirion.write_text("#!/bin/sh\ntouch started\nsleep 1\necho '{\"exit_code\": 0, \"model_steps\": 1}'\n")
        tirion.chmod(0o700)
        with Queue.open(self.evidence) as queue:
            queue.enqueue("in-progress")
            queue.enqueue("next")
            worker = subprocess.Popen(
                [sys.executable, "-c", TIRION_ONLY_WORKER, str(self.evidence)], cwd=ROOT,
                env={**os.environ, "PATH": f"{tirion.parent}{os.pathsep}{os.environ['PATH']}"},
                stdout=subprocess.DEVNULL, start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 10
                while not (self.evidence / "started").exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                # A terminal sends Ctrl-C to the whole foreground process group, not only the worker.
                os.killpg(worker.pid, signal.SIGINT)
                self.assertEqual(worker.wait(10), 0)
            finally:
                worker.kill()
                worker.wait()
            self.assertEqual([(row["case_id"], row["status"], row["reason"]) for row in queue.cases()],
                             [("in-progress", "solved", None), ("next", "queued", None)])
            self.assertEqual(list(queue.events())[-1]["event"], "report_written")

    def test_failed_report_write_is_logged_and_does_not_fail_the_stop(self):
        with Queue.open(self.evidence) as queue:
            queue.enqueue("needs-repair")
            with patch("repair.queue.run_case", return_value=0):
                with patch("repair.queue.atomic_write", side_effect=OSError("disk full")):
                    self.consume(queue)
            last = list(queue.events())[-1]
            self.assertEqual((last["event"], last["reason"]), ("report_failed", "disk full"))
            self.assertEqual(queue.cases()[0]["status"], "solved")
            self.assertFalse((self.evidence / "morning-report.md").exists())

    def test_existing_single_case_checkpoint_is_not_adopted_by_queue(self):
        case = Case(self.evidence, "existing")
        with case.locked():
            case.json("checkpoint.json", {"case": "existing", "completed": {}})
        with Queue.open(self.evidence) as queue, self.assertRaises(Blocked):
            queue.enqueue("existing")
