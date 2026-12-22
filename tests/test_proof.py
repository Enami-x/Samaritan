import unittest
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from verifier.checks import authenticated_event
from verifier.offline import OfflineProvider
from verifier.checks import app_matches
from verifier.proof import (CHECK_NAMES, FIXTURES, comparison, forged_event, invalid_events,
                            run_fixture, snapshot, verify)
from verifier.provider import ProofBlocked


# Each weakening removes one guard from fixtures/order_app.py: (exact edits, invalid cases it lets through).
WEAKENED_GUARDS = {
    "amount": ([(" AND amount = ?", ""), ('intent["amount_received"], ', "")],
               {"amount_short", "amount_excess"}),
    "currency": ([(" AND currency = ?", ""), (', intent["currency"]', "")], {"currency_mismatch"}),
    "intent": ([(" AND intent = ?", ""), ('intent["id"], ', "")], {"intent_mismatch"}),
    "order": ([("WHERE id = ? AND", "WHERE"), ('(order_id, intent["id"],', '(intent["id"],')],
              {"unknown_order"}),
    "livemode": ([('event["livemode"] is not False or ', "")], {"livemode_event"}),
    "status": ([(' or intent["status"] != "succeeded"', "")], {"payment_not_succeeded"}),
}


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
        self.assertEqual(set(fixed_checks["app.rejects_invalid_events"]["cases"].values()), {"ignored"})
        self.assertEqual(tuple(fixed_checks["app.rejects_invalid_events"]["cases"]), tuple(invalid_events(
            {"id": "o", "intent": "pi", "amount": 1250, "currency": "usd"})))

    def test_candidate_uses_both_files_and_runs_the_same_checks(self):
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

    def test_unmodified_forged_event_is_accepted_so_each_invalid_case_tests_one_guard(self):
        order = {"id": "samaritan-control", "intent": "pi_control", "amount": 1250, "currency": "usd"}
        with TemporaryDirectory() as tmp:
            run_fixture("fixed", tmp, "seed", order)
            run_fixture("fixed", tmp, "deliver", forged_event(order, "control"))
            state = snapshot(Path(tmp) / "orders.sqlite3", order)
        self.assertTrue(app_matches(state, order, "paid", ("evt_samaritan_control",), orders=1))
        control = forged_event(order, "control")
        for label, event in invalid_events(order).items():
            changed = [key for key in ("livemode",) if event[key] != control[key]]
            changed += [key for key, value in event["data"]["object"].items()
                        if value != control["data"]["object"][key]]
            self.assertEqual(len(changed), 1, label)

    def test_every_weakened_fulfill_guard_fails_only_the_invalid_event_check(self):
        original = (FIXTURES / "order_app.py").read_text(encoding="utf-8")
        for guard, (edits, accepted) in WEAKENED_GUARDS.items():
            source = original
            for old, new in edits:
                self.assertEqual(source.count(old), 1, f"{guard}: {old!r}")
                source = source.replace(old, new)
            with self.subTest(guard=guard), TemporaryDirectory() as tmp:
                directory = Path(tmp)
                (directory / "order_app.py").write_text(source, encoding="utf-8")
                copyfile(FIXTURES / "fixed/webhook.py", directory / "webhook.py")
                result = verify(OfflineProvider(), "candidate", candidate_dir=directory)
            self.assertEqual(result["status"], "fail")
            self.assertEqual([c["check"] for c in result["checks"] if not c["passed"]],
                             ["app.rejects_invalid_events"])
            cases = next(c for c in result["checks"] if c["check"] == "app.rejects_invalid_events")["observed"]["cases"]
            self.assertEqual({label for label, outcome in cases.items() if outcome == "accepted"}, accepted)

    def test_crash_on_delivery_is_a_failed_check_with_its_error(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            copyfile(FIXTURES / "order_app.py", directory / "order_app.py")
            (directory / "webhook.py").write_text("def on_event(event, fulfill):\n    raise RuntimeError('boom')\n")
            result = verify(OfflineProvider(), "candidate", candidate_dir=directory)
        checks = {c["check"]: c for c in result["checks"]}
        self.assertEqual(result["status"], "fail")
        self.assertEqual({name for name, c in checks.items() if not c["passed"]},
                         {"app.success", "app.duplicate", "app.decline", "app.rejects_invalid_events"})
        self.assertEqual(checks["app.success"]["observed"]["app_error"], "RuntimeError: boom")
        self.assertEqual(set(checks["app.rejects_invalid_events"]["observed"]["cases"].values()), {"crashed"})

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
            child.return_value.returncode = 0
            run_fixture("fixed", tmp, "deliver", event)
        self.assertEqual(child.call_args.args[0][2:], [
            str(FIXTURES / "order_app.py"), str(FIXTURES / "fixed/webhook.py"), "deliver",
        ])
        self.assertEqual(child.call_args.kwargs["cwd"], tmp)
        self.assertEqual(child.call_args.kwargs["env"], {})
        self.assertNotIn("private-value", child.call_args.kwargs["input"])
