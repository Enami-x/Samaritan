**Likely cause:** `webhook.py` checks for `payment_intent.success`, but Stripe emits `payment_intent.succeeded`. Successful events are therefore ignored.

**Smallest complete fix:** Change the event-type condition to:

```python
if event["type"] == "payment_intent.succeeded":
    fulfill(event)
```

**Preserve behavior:** Call `fulfill` only for successful PaymentIntent events. Leave all validation, test-mode filtering, order/amount/currency matching, transaction handling, and duplicate-delivery idempotency to the supplied callback. Ignore failed and unrelated events without raising.
