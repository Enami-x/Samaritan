"""Order webhook subscription."""


def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        fulfill(event)
