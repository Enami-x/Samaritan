"""Order webhook subscription."""


def on_event(event, fulfill):
    if not isinstance(event, dict) or event.get("type") != "payment_intent.succeeded":
        return
    data = event.get("data")
    if not isinstance(data, dict):
        return
    intent = data.get("object")
    if isinstance(intent, dict) and intent.get("status") == "succeeded":
        fulfill(event)
