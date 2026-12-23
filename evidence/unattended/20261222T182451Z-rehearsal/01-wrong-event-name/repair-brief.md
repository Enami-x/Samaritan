**Likely cause:** `webhook.py` listens for the wrong Stripe event name. Stripe sends `payment_intent.succeeded`, but the handler checks `payment_intent.success`, so successful events are ignored.

**Smallest complete fix:** Change the event-type condition to:

```python
if event["type"] == "payment_intent.succeeded":
    fulfill(event)
```

**Preserve behavior:** Only forward successful PaymentIntent events to `fulfill`. Do not add fulfillment logic in `webhook.py`; the supplied callback already enforces test-mode, status, order/intent/amount/currency matching, transaction safety, and duplicate-delivery idempotency.
