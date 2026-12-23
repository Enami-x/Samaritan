"""Order webhook subscription."""


def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        intent = event["data"]["object"]
        adapted = {**event, "data": {**event["data"], "object": {
            **intent, "amount": intent["amount_received"],
        }}}
        fulfill(adapted)
