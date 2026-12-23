"""Order webhook subscription."""


def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        intent = event["data"]["object"]
        metadata = {**intent["metadata"], "orderId": intent["metadata"].get("order_id")}
        adapted = {**event, "data": {**event["data"], "object": {**intent, "metadata": metadata}}}
        fulfill(adapted)
