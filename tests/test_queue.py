import io
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.__main__ import main
from repair.queue import APPROVAL_REASON, Queue, work
from repair.report import morning_report
from repair.state import Blocked, Case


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

        def run(_case):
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
            with patch("repair.queue.run_case", side_effect=RuntimeError("unexpected")):
                with self.assertRaises(RuntimeError):
                    self.consume(queue)
            report = (self.evidence / "morning-report.md").read_text(encoding="utf-8")
            self.assertIn("## explodes — running", report)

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
