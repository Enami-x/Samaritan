"""Order webhook subscription."""


def on_event(event, fulfill):
    if event["type"].startswith("payment_intent."):
        fulfill(event)
