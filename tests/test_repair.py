import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.state import Blocked, Case, STAGES, digest
from repair.workflow import BASE_FILES, baseline, parse_report, run_case
from verifier.proof import CHECK_NAMES


class RepairCheckpointTests(unittest.TestCase):
    def test_baseline_is_genuine_failing_evidence(self):
        with TemporaryDirectory() as directory:
            case = Case(Path(directory), "baseline-check")
            with case.locked():
                stage = baseline(case)
                self.assertEqual(stage["failed_check"], "app.success")
                failure = case.load("baseline-failure.json")
                self.assertIs(failure["passed"], False)
                self.assertEqual(failure["observed"]["order"][-1], "pending")

    def test_restart_uses_the_patch_checkpoint_without_repeating_stages(self):
        with TemporaryDirectory() as directory:
            case = Case(Path(directory), "restart-check")
            patch_hash = digest(BASE_FILES)
            with (case.locked(), patch("repair.workflow.investigate", return_value={}) as investigate,
                  patch("repair.workflow.build", return_value={"candidate_sha256": patch_hash}) as build,
                  patch("repair.workflow.wait_for_stop", side_effect=SystemExit(143)),
                  patch("repair.workflow.prove", return_value={"status": "pass"}) as prove,
                  patch("builtins.print")):
                with self.assertRaises(SystemExit) as stopped:
                    run_case(case, wait_after_patch=True)
                self.assertEqual(stopped.exception.code, 143)
                self.assertEqual(tuple(case.state()["completed"]), STAGES[:3])
                prove.assert_not_called()
                self.assertEqual(run_case(case), 0)
                investigate.assert_called_once()
                build.assert_called_once()
                prove.assert_called_once_with(case, patch_hash)
                events = [json.loads(line) for line in (case.path / "restart.jsonl").read_text().splitlines()]
                resumed = next(event for event in events if event["event"] == "resumed")
                self.assertEqual(resumed["next_stage"], "verification")
                self.assertEqual(resumed["candidate_sha256"], patch_hash)

    def test_report_cannot_pass_with_missing_checks(self):
        checks = [{"check": name, "passed": True} for name in CHECK_NAMES[:-1]]
        report = {"provider": "offline-test-double", "status": "pass",
                  "results": [{"fixture": "candidate", "status": "pass", "checks": checks}]}
        with self.assertRaises(Blocked):
            parse_report(report, "candidate", "pass")
