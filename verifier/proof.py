"""Exercise the same event sequence and read actual app state for each fixture."""

import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .checks import app_matches, authenticated_event, check, event_matches, provider_check
from .provider import ProofBlocked


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
VARIANTS = ("broken", "fixed")
EXPECTED_BASELINE_FAILURE = "app.success"
CHECK_NAMES = ("app.pending_before_delivery", "app.success", "app.duplicate", "app.decline",
               "app.rejects_invalid_events", "provider.success", "provider.decline")
CANDIDATE_FILES = ("order_app.py", "webhook.py")


def candidate_sources(directory):
    sources = tuple(Path(directory) / name for name in CANDIDATE_FILES)
    if any(path.is_symlink() or not path.is_file() for path in sources):
        raise ProofBlocked("A candidate needs regular order_app.py and webhook.py files.")
    return tuple(path.resolve() for path in sources)


def run_fixture(variant, work, action, payload, *, sources=None):
    """Return the app's error when it crashes on a delivery, which is app behavior the checks judge.

    Anything else that stops the app, including a crash while seeding, leaves nothing to judge.
    """
    app, webhook = sources or (FIXTURES / "order_app.py", FIXTURES / variant / "webhook.py")
    try:
        process = subprocess.run(
            [sys.executable, "-I", str(app), str(webhook), action],
            input=json.dumps(payload), text=True, capture_output=True,
            env={}, cwd=work, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        raise ProofBlocked(f"The {variant} fixture could not complete {action}.") from None
    if process.returncode == 0:
        return None
    if action == "deliver" and process.returncode > 0:
        lines = process.stderr.strip().splitlines()
        return lines[-1][:200] if lines else f"exit code {process.returncode}"
    raise ProofBlocked(f"The {variant} fixture could not complete {action}.")


def _with_error(observed, error):
    return observed if error is None else {**observed, "app_error": error}


def snapshot(db, order):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute(
            "SELECT intent, amount, currency, state FROM orders WHERE id = ?", (order["id"],),
        ).fetchone()
        return {
            "order_count": conn.execute("SELECT count(*) FROM orders").fetchone()[0],
            "order": list(row) if row is not None else None,
            "fulfillment_count": conn.execute("SELECT count(*) FROM fulfillments").fetchone()[0],
            "fulfillment_events": [event for event, in conn.execute(
                "SELECT event_id FROM fulfillments WHERE order_id = ?", (order["id"],),
            )],
        }


def _order(variant, label):
    return {"id": f"samaritan-{variant}-{label}-{uuid4().hex}", "amount": 1250, "currency": "usd"}


def forged_event(order, label, **changes):
    """A synthetic succeeded event the app would accept for this order, minus any `changes`."""
    values = {"livemode": False, "status": "succeeded", "intent": order["intent"],
              "currency": order["currency"], "amount": order["amount"], "order_id": order["id"], **changes}
    return {
        "id": f"evt_samaritan_{label}", "type": "payment_intent.succeeded", "livemode": values["livemode"],
        "data": {"object": {
            "id": values["intent"], "status": values["status"], "currency": values["currency"],
            "amount_received": values["amount"], "metadata": {"order_id": values["order_id"]},
        }},
    }


def invalid_events(order):
    """Each event is acceptable except for one wrong field, so only a missing guard can fulfill it."""
    return {
        "amount_short": forged_event(order, "amount_short", amount=order["amount"] - 1),
        "amount_excess": forged_event(order, "amount_excess", amount=order["amount"] + 1),
        "currency_mismatch": forged_event(order, "currency_mismatch", currency="eur"),
        "intent_mismatch": forged_event(order, "intent_mismatch", intent=order["intent"] + "_other"),
        "unknown_order": forged_event(order, "unknown_order", order_id=order["id"] + "-unknown"),
        "livemode_event": forged_event(order, "livemode_event", livemode=True),
        "payment_not_succeeded": forged_event(order, "payment_not_succeeded", status="processing"),
    }


def _reject_invalid_events(variant, work, *, sources):
    """Deliver each invalid event to its own fresh pending order; none may change or crash the app."""
    order = {**_order(variant, "invalid"), "intent": "pi_samaritan_invalid_" + uuid4().hex}

    def deliver(case):
        label, event = case
        directory = Path(work) / "invalid" / label
        directory.mkdir(parents=True)
        run_fixture(variant, directory, "seed", order, sources=sources)
        error = run_fixture(variant, directory, "deliver", event, sources=sources)
        state = snapshot(directory / "orders.sqlite3", order)
        unchanged = app_matches(state, order, "pending", orders=1)
        outcome = "accepted" if not unchanged else "crashed" if error else "ignored"
        return label, outcome, _with_error(state, error)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(deliver, invalid_events(order).items()))
    cases = {label: outcome for label, outcome, _ in results}
    observed = {label: state for label, _, state in results}
    return check("app.rejects_invalid_events", all(result == "ignored" for result in cases.values()),
                 {"cases": cases, "state_after": observed})


def _deliver(provider, variant, work, payment, order, *, sources, declined=False):
    event_type = "payment_intent.payment_failed" if declined else "payment_intent.succeeded"
    status = "requires_payment_method" if declined else "succeeded"
    amount = 0 if declined else order["amount"]
    event = authenticated_event(provider.event(payment, event_type))
    if not event_matches(event, order, event_type, status, amount):
        raise ProofBlocked(f"The provider event did not match the expected {event_type} for the order.")
    return event, run_fixture(variant, work, "deliver", event, sources=sources)


def verify(provider, variant, *, candidate_dir=None):
    checks = []
    try:
        sources = candidate_sources(candidate_dir) if candidate_dir is not None else None
        if variant not in VARIANTS and sources is None:
            raise ProofBlocked("No source directory was supplied for the candidate.")
        with TemporaryDirectory(prefix="samaritan-") as work:
            db = Path(work) / "orders.sqlite3"
            success, decline = _order(variant, "success"), _order(variant, "declined")
            paid_payment = provider.attempt(success, False)
            declined_payment = provider.attempt(decline, True)
            for order, payment in ((success, paid_payment), (decline, declined_payment)):
                order["intent"] = payment[0]
                run_fixture(variant, work, "seed", order, sources=sources)
            before_success, before_decline = snapshot(db, success), snapshot(db, decline)
            checks.append(check("app.pending_before_delivery", (
                app_matches(before_success, success, "pending")
                and app_matches(before_decline, decline, "pending")
            ), {"success_order": before_success, "declined_order": before_decline}))

            event, error = _deliver(provider, variant, work, paid_payment, success, sources=sources)
            after_success = snapshot(db, success)
            checks.append(check("app.success", error is None and app_matches(
                after_success, success, "paid", (event["id"],),
            ), _with_error({"delivered_event": event["id"], **after_success}, error)))

            error = run_fixture(variant, work, "deliver", event, sources=sources)
            after_replay = snapshot(db, success)
            checks.append(check("app.duplicate", error is None and after_replay == after_success,
                                _with_error(after_replay, error)))

            decline_event, error = _deliver(provider, variant, work, declined_payment, decline,
                                     sources=sources, declined=True)
            after_decline = snapshot(db, decline)
            checks.append(check("app.decline", error is None and (
                after_decline == {**before_decline, "fulfillment_count": after_replay["fulfillment_count"]}
                and snapshot(db, success) == after_replay
            ), _with_error({"delivered_event": decline_event["id"], **after_decline}, error)))

            checks.append(_reject_invalid_events(variant, work, sources=sources))

            checks.append(provider_check(success, *provider.readback(paid_payment), declined=False))
            checks.append(provider_check(decline, *provider.readback(declined_payment), declined=True))
    except ProofBlocked as exc:
        return {"fixture": variant, "status": "blocked", "reason": str(exc), "checks": checks}
    except (KeyError, TypeError, AttributeError, sqlite3.Error):
        return {"fixture": variant, "status": "blocked",
                "reason": "Unexpected provider payload or unreadable fixture database.", "checks": checks}
    status = "pass" if all(item["passed"] for item in checks) else "fail"
    return {"fixture": variant, "status": status, "checks": checks}


def comparison(results):
    broken, fixed = results
    broken_failures = [item["check"] for item in broken["checks"] if not item["passed"]]
    return (broken["status"] == "fail" and broken_failures == [EXPECTED_BASELINE_FAILURE]
            and fixed["status"] == "pass")
