**Likely cause:** `webhook.py` listens for `payment_intent.success`, but Stripe emits `payment_intent.succeeded`. Successful events are therefore ignored.

**Smallest complete fix:** Change the event-type check to:

```python
if event["type"] == "payment_intent.succeeded":
    fulfill(event)
```

**Behavior to preserve:** Forward only successful PaymentIntent events to `fulfill`. Leave validation of test mode, payment status, order/intent/amount/currency matching, database updates, and duplicate-event idempotency to the supplied callback. Ignore unrelated events without changing orders.
