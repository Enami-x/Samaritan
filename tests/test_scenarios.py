import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.scenarios import DEFAULT_SCENARIO, SCENARIOS
from repair.state import Blocked, Case, NotReproduced
from repair.workflow import run_case
from verifier.offline import OfflineProvider
from verifier.proof import verify


def failed_checks(name):
    with TemporaryDirectory() as directory:
        for file, text in SCENARIOS[name].sources().items():
            (Path(directory) / file).write_text(text, encoding="utf-8")
        result = verify(OfflineProvider(), "candidate", candidate_dir=directory)
    return result["status"], tuple(item["check"] for item in result["checks"] if not item["passed"])


class ScenarioTests(unittest.TestCase):
    def test_every_scenario_fails_exactly_its_planted_checks(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = dict(zip(SCENARIOS, pool.map(failed_checks, SCENARIOS)))
        for name, scenario in SCENARIOS.items():
            with self.subTest(scenario=name):
                self.assertEqual(results[name], ("fail" if scenario.failing else "pass", scenario.failing))

    def test_customer_files_do_not_give_the_bug_away(self):
        for name, scenario in SCENARIOS.items():
            text = "".join(scenario.sources().values()).lower()
            for hint in ("incorrect", "correct stripe", "bug", "scenario", name):
                self.assertNotIn(hint, text, name)

    def test_healthy_app_stops_before_any_agent_runs(self):
        with TemporaryDirectory() as directory:
            case = Case(Path(directory), "healthy")
            with (case.locked(), patch("repair.workflow.omega") as omega, patch("builtins.print"),
                  patch("repair.workflow.repair_with_tirion") as tirion):
                with self.assertRaises(NotReproduced):
                    run_case(case, scenario="healthy-app")
            omega.assert_not_called()
            tirion.assert_not_called()
            self.assertFalse((case.path / "patch.diff").exists())

    def test_agents_see_the_complaint_and_both_files_but_not_the_answer_key(self):
        with TemporaryDirectory() as directory:
            case = Case(Path(directory), "prompt")
            with (case.locked(), patch("builtins.print"),
                  patch("repair.workflow.omega", side_effect=Blocked("stop here")) as omega):
                with self.assertRaises(Blocked):
                    run_case(case, scenario="crash-on-payment")
            prompt = omega.call_args.kwargs["prompt"]
        self.assertIn(SCENARIOS["crash-on-payment"].complaint, prompt)
        self.assertIn("Customer order_app.py", prompt)
        self.assertIn("Customer webhook.py", prompt)
        self.assertIn("KeyError: 'amount'", prompt)
        self.assertNotIn("crash-on-payment", prompt)

    def test_case_cannot_resume_as_another_scenario(self):
        with TemporaryDirectory() as directory:
            case = Case(Path(directory), "fixed-scenario")
            with case.locked(), patch("builtins.print"), patch("repair.workflow.baseline", side_effect=Blocked("stop")):
                with self.assertRaises(Blocked):
                    run_case(case)
                self.assertEqual(case.state()["scenario"], DEFAULT_SCENARIO)
                with self.assertRaisesRegex(Blocked, "cannot run scenario healthy-app"):
                    run_case(case, scenario="healthy-app")
