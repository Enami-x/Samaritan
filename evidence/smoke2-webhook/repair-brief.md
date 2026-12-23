**Likely cause:** `webhook.py` listens for `payment_intent.success`, but Stripe sends `payment_intent.succeeded`. Successful payments therefore never call `fulfill`, leaving orders pending.

**Smallest fix:** Change the event-type comparison to:

```python
if event["type"] == "payment_intent.succeeded":
    fulfill(event)
```

**Preserve behavior:** Only invoke `fulfill(event)` for successful PaymentIntent events. Leave failed or unrelated events untouched. Do not add fulfillment/order validation or idempotency logic here: `order_app.py`’s supplied callback already owns matching, transaction handling, and duplicate-event protection.
