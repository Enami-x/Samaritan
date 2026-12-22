"""Exercise the same event sequence and read actual app state for each fixture."""

import json
import sqlite3
import subprocess
import sys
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
               "provider.success", "provider.decline")
CANDIDATE_FILES = ("order_app.py", "webhook.py")


def candidate_sources(directory):
    sources = tuple(Path(directory) / name for name in CANDIDATE_FILES)
    if any(path.is_symlink() or not path.is_file() for path in sources):
        raise ProofBlocked("A candidate needs regular order_app.py and webhook.py files.")
    return tuple(path.resolve() for path in sources)


def run_fixture(variant, work, action, payload, *, sources=None):
    app, webhook = sources or (FIXTURES / "order_app.py", FIXTURES / variant / "webhook.py")
    try:
        subprocess.run(
            [sys.executable, "-I", str(app), str(webhook), action],
            input=json.dumps(payload), text=True, capture_output=True, check=True,
            env={}, cwd=work, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        raise ProofBlocked(f"The {variant} fixture could not complete {action}.") from None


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


def _deliver(provider, variant, work, payment, order, *, sources, declined=False):
    event_type = "payment_intent.payment_failed" if declined else "payment_intent.succeeded"
    status = "requires_payment_method" if declined else "succeeded"
    amount = 0 if declined else order["amount"]
    event = authenticated_event(provider.event(payment, event_type))
    if not event_matches(event, order, event_type, status, amount):
        raise ProofBlocked(f"The provider event did not match the expected {event_type} for the order.")
    run_fixture(variant, work, "deliver", event, sources=sources)
    return event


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

            event = _deliver(provider, variant, work, paid_payment, success, sources=sources)
            after_success = snapshot(db, success)
            checks.append(check("app.success", app_matches(
                after_success, success, "paid", (event["id"],),
            ), {"delivered_event": event["id"], **after_success}))

            run_fixture(variant, work, "deliver", event, sources=sources)
            after_replay = snapshot(db, success)
            checks.append(check("app.duplicate", after_replay == after_success, after_replay))

            decline_event = _deliver(provider, variant, work, declined_payment, decline,
                                     sources=sources, declined=True)
            after_decline = snapshot(db, decline)
            checks.append(check("app.decline", (
                after_decline == {**before_decline, "fulfillment_count": after_replay["fulfillment_count"]}
                and snapshot(db, success) == after_replay
            ), {"delivered_event": decline_event["id"], **after_decline}))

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
