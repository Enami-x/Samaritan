"""Order webhook subscription."""


def on_event(event, fulfill):
    if isinstance(event, dict) and event.get("type") == "payment_intent.succeeded":
        fulfill(event)
