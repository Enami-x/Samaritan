"""Dispatch successful Stripe PaymentIntent events to fulfillment."""


def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        fulfill(event)
