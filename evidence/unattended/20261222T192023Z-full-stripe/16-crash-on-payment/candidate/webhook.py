"""Order webhook subscription."""


def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        data = event["data"]
        intent = data["object"]
        adapted_event = {
            **event,
            "data": {**data, "object": {**intent, "amount": intent.get("amount_received")}},
        }
        fulfill(adapted_event)
