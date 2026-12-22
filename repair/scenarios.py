"""Synthetic customer cases. Each plants one bug in the healthy app, or none at all.

`failing` is the answer key. It checks that the planted bug behaves as intended and is never shown to an
agent; the investigator gets only the complaint, the app and the checks that were observed to fail.
"""

from dataclasses import dataclass

from .workers import ROOT


APP = ROOT / "fixtures/order_app.py"
WEBHOOK = ROOT / "fixtures/fixed/webhook.py"
NEUTRAL = ("Order webhook subscription with the correct Stripe event name.", "Order webhook subscription.")
NO_AMOUNT_GUARD = ((" AND amount = ?", ""), ('intent["amount_received"], ', ""))
NO_PENDING_GUARD = ("\n           AND state = 'pending'", "")


@dataclass(frozen=True)
class Scenario:
    complaint: str
    failing: tuple
    app: tuple = ()
    webhook: tuple = ()

    def sources(self):
        """Return the customer's files. Every edit must match exactly once, or the bug is not planted."""
        files = {}
        for path, edits in ((APP, self.app), (WEBHOOK, (NEUTRAL, *self.webhook))):
            text = path.read_text(encoding="utf-8")
            for old, new in edits:
                if text.count(old) != 1:
                    raise ValueError(f"Scenario edit does not match {path.name} exactly once: {old!r}")
                text = text.replace(old, new)
            files[path.name] = text
        return files


DEFAULT_SCENARIO = "wrong-event-name"
SCENARIOS = {
    "wrong-event-name": Scenario(
        "A successful payment leaves the order unpaid.", ("app.success",),
        webhook=(("payment_intent.succeeded", "payment_intent.success"),)),
    "dollars-for-cents": Scenario(
        "Stripe shows the full amount was paid, but no order is ever marked paid.", ("app.success",),
        app=(('intent["amount_received"]', 'intent["amount_received"] / 100'),)),
    "wrong-metadata-key": Scenario(
        "Payments succeed in Stripe and our webhook returns no error, but orders stay pending.",
        ("app.success",),
        app=(('intent["metadata"]["order_id"]', 'intent["metadata"].get("orderId")'),)),
    "double-fulfillment": Scenario(
        "Some customers are sent the same order twice after paying once.", ("app.duplicate",),
        app=(NO_PENDING_GUARD, ("order_id TEXT PRIMARY KEY REFERENCES", "order_id TEXT NOT NULL REFERENCES"))),
    "fulfills-declined": Scenario(
        "We shipped orders whose card payments were declined.",
        ("app.decline", "app.rejects_invalid_events"),
        app=((' or intent["status"] != "succeeded"', ""), *NO_AMOUNT_GUARD),
        webhook=(('event["type"] == "payment_intent.succeeded"', 'event["type"].startswith("payment_intent.")'),)),
    "accepts-wrong-amount": Scenario(
        "An order was fulfilled although the customer paid less than the order total.",
        ("app.rejects_invalid_events",), app=NO_AMOUNT_GUARD),
    "accepts-wrong-currency": Scenario(
        "An order priced in USD was marked paid by a payment in another currency.",
        ("app.rejects_invalid_events",),
        app=((" AND currency = ?", ""), (', intent["currency"]', ""))),
    "crash-on-payment": Scenario(
        "Our webhook returns an error for every successful payment.",
        ("app.success", "app.duplicate", "app.rejects_invalid_events"),
        app=(('intent["amount_received"]', 'intent["amount"]'),)),
    "crash-on-redelivery": Scenario(
        "Stripe keeps retrying some webhooks because our endpoint errors on them, although those orders are paid.",
        ("app.duplicate",), app=(NO_PENDING_GUARD,)),
    "healthy-app": Scenario("A customer says their payment did not go through.", ()),
}
