**Likely cause:** `fulfill()` compares `intent["amount"]`, but normalized Stripe PaymentIntent events provide `amount_received`. Passing the event unchanged causes `KeyError: 'amount'`, so Stripe retries and no orders are fulfilled.

**Smallest complete fix:** In `webhook.py`, adapt the PaymentIntent object before calling `fulfill`: copy the event/object and map `amount_received` to the callback’s expected `amount` field. Do not mutate the original event.

```python
def on_event(event, fulfill):
    if event["type"] != "payment_intent.succeeded":
        return

    intent = dict(event["data"]["object"])
    intent["amount"] = intent["amount_received"]
    adapted_event = dict(event, data={"object": intent})
    fulfill(adapted_event)
```

**Preserve behavior:** Keep fulfillment and validation in `fulfill()`: it must continue ignoring live-mode and non-succeeded payments, require matching order ID/PaymentIntent/amount/currency, leave invalid events unchanged, and rely on the pending-to-paid update so duplicate deliveries do not create another fulfillment.
