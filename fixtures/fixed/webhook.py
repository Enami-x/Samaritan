"""Order webhook subscription with the correct Stripe event name."""


def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        fulfill(event)
