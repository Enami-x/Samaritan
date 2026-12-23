**Likely cause:** `webhook.py` listens for `payment_intent.success`, but Stripe emits `payment_intent.succeeded`. Successful events are therefore never passed to `fulfill`.

**Smallest complete fix:** Change the event-type check:

```python
def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        fulfill(event)
```

**Preserve behavior:**  
- Do not fulfill `payment_intent.payment_failed` or unrelated events.  
- Continue delegating live/test-mode filtering, PaymentIntent/order/amount/currency validation, database updates, and duplicate-delivery idempotency to `fulfill`.  
- Leave unmatched or live-mode events unchanged.
