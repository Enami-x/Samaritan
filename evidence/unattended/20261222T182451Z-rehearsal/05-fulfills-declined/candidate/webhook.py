"""Order webhook subscription."""


def on_event(event, fulfill):
    if (
        event["type"] == "payment_intent.succeeded"
        and event["livemode"] is False
        and event["data"]["object"]["status"] == "succeeded"
    ):
        fulfill(event)
