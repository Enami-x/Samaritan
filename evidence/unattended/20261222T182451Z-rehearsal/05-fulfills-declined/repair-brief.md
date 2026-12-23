**Likely cause:** `webhook.on_event` fulfills for every `payment_intent.*` event, including failures. Also, `fulfill` validates intent/currency/order state but not `amount_received`, allowing short or excess payments.

**Smallest complete fix:**
1. In `webhook.py`, call `fulfill` only for test-mode, successful PaymentIntent events whose object status is `succeeded`:
```python
def on_event(event, fulfill):
    if (
        event["type"] == "payment_intent.succeeded"
        and event["livemode"] is False
        and event["data"]["object"]["status"] == "succeeded"
    ):
        fulfill(event)
```

2. In `order_app.py`, add the received-amount check to the conditional update:
```python
WHERE id = ? AND intent = ? AND currency = ? AND amount = ?
AND state = 'pending'
```
and pass `intent["amount_received"]` as the final parameter.

**Behavior to preserve:**  
- Ignore invalid, live-mode, failed, mismatched, or unknown events without changing orders or fulfillments.  
- Keep fulfillment idempotent: duplicate successful events must not create another fulfillment.  
- Do not raise for events that should be ignored, since errors trigger Stripe retries.
