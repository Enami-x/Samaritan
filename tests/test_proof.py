import unittest
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from verifier.checks import authenticated_event
from verifier.offline import OfflineProvider
from verifier.proof import CHECK_NAMES, FIXTURES, comparison, run_fixture, verify
from verifier.provider import ProofBlocked


class ProofTests(unittest.TestCase):
    def test_same_checks_reproduce_bug_and_verify_fix(self):
        provider = OfflineProvider()
        broken, fixed = (verify(provider, variant) for variant in ("broken", "fixed"))
        self.assertTrue(comparison([broken, fixed]))
        self.assertEqual([c["check"] for c in broken["checks"]], [c["check"] for c in fixed["checks"]])
        self.assertEqual([c["check"] for c in broken["checks"] if not c["passed"]], ["app.success"])
        fixed_checks = {c["check"]: c["observed"] for c in fixed["checks"]}
        self.assertEqual(fixed_checks["app.success"]["order"][-1], "paid")
        self.assertEqual(fixed_checks["app.duplicate"]["fulfillment_count"], 1)
        self.assertEqual(fixed_checks["app.decline"]["order"][-1], "pending")

    def test_candidate_uses_both_files_and_runs_the_same_six_checks(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            copyfile(FIXTURES / "order_app.py", directory / "order_app.py")
            copyfile(FIXTURES / "broken/webhook.py", directory / "webhook.py")
            broken = verify(OfflineProvider(), "candidate", candidate_dir=directory)
            copyfile(FIXTURES / "fixed/webhook.py", directory / "webhook.py")
            fixed = verify(OfflineProvider(), "candidate", candidate_dir=directory)
            (directory / "order_app.py").write_text("raise RuntimeError('wrong candidate app')\n")
            invalid = verify(OfflineProvider(), "candidate", candidate_dir=directory)
        self.assertTrue(comparison([broken, fixed]))
        self.assertEqual(tuple(c["check"] for c in fixed["checks"]), CHECK_NAMES)
        self.assertEqual(invalid["status"], "blocked")

    def test_incomplete_candidate_does_not_fall_back_to_a_fixture(self):
        with TemporaryDirectory() as tmp:
            result = verify(OfflineProvider(), "candidate", candidate_dir=tmp)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["checks"], [])

    def test_provider_readback_can_fail_an_otherwise_fixed_fixture(self):
        class WrongAmount(OfflineProvider):
            def readback(self, payment):
                intent, ledger = super().readback(payment)
                if intent["status"] == "succeeded":
                    ledger["data"][0]["amount_captured"] += 1
                return intent, ledger

        result = verify(WrongAmount(), "fixed")
        self.assertEqual(result["status"], "fail")
        self.assertEqual([c["check"] for c in result["checks"] if not c["passed"]], ["provider.success"])

    def test_extra_provider_charge_fails_fixed_fixture(self):
        class ExtraCharge(OfflineProvider):
            def readback(self, payment):
                intent, ledger = super().readback(payment)
                if intent["status"] == "succeeded":
                    ledger["data"].append({**ledger["data"][0], "id": "ch_second"})
                return intent, ledger

        result = verify(ExtraCharge(), "fixed")
        self.assertEqual(result["status"], "fail")
        self.assertEqual([c["check"] for c in result["checks"] if not c["passed"]], ["provider.success"])

    def test_missing_provider_event_is_blocked_not_a_reproduced_bug(self):
        class NoEvent(OfflineProvider):
            def event(self, payment, event_type):
                raise ProofBlocked("No provider event")

        blocked = verify(NoEvent(), "broken")
        self.assertEqual(blocked["status"], "blocked")
        self.assertFalse(comparison([blocked, verify(OfflineProvider(), "fixed")]))

    def test_fixture_gets_no_inherited_environment_or_client_secret(self):
        provider = OfflineProvider()
        payment = provider.attempt({"id": "demo", "amount": 1250, "currency": "usd"}, False)
        raw = provider.event(payment, "payment_intent.succeeded")
        raw["data"]["object"]["client_secret"] = "private-value"
        raw["data"]["object"]["metadata"]["unrelated"] = "private-value"
        event = authenticated_event(raw)
        with TemporaryDirectory() as tmp, patch("verifier.proof.subprocess.run") as child:
            run_fixture("fixed", tmp, "deliver", event)
        self.assertEqual(child.call_args.args[0][2:], [
            str(FIXTURES / "order_app.py"), str(FIXTURES / "fixed/webhook.py"), "deliver",
        ])
        self.assertEqual(child.call_args.kwargs["cwd"], tmp)
        self.assertEqual(child.call_args.kwargs["env"], {})
        self.assertNotIn("private-value", child.call_args.kwargs["input"])
