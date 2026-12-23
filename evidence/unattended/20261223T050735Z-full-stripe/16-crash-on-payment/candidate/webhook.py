"""Order webhook subscription."""


def on_event(event, fulfill):
    if event["type"] != "payment_intent.succeeded":
        return

    intent = dict(event["data"]["object"])
    intent["amount"] = intent["amount_received"]
    adapted_event = dict(event, data={"object": intent})
    fulfill(adapted_event)
