**Likely cause:** `webhook.py` fulfills every `payment_intent.*` event, including `payment_intent.payment_failed`. Also, `fulfill()` matches intent and currency but does not verify `amount_received`, so short/excess payments can mark an order paid.

**Smallest complete fix:**
1. In `webhook.py`, call `fulfill` only for a successful PaymentIntent event whose object status is `succeeded`:
```python
def on_event(event, fulfill):
    if (
        event["type"] == "payment_intent.succeeded"
        and event["data"]["object"]["status"] == "succeeded"
    ):
        fulfill(event)
```

2. In `order_app.py`, require the received amount to exactly equal the order amount in the existing conditional update:
```sql
WHERE id = ? AND intent = ? AND currency = ? AND amount = ?
  AND state = 'pending'
```
Pass `intent["amount_received"]` as the new SQL parameter.

**Preserve:** Ignore live-mode events, leave unmatched/invalid events without state changes, and retain the `pending`-only update so duplicate deliveries cannot create another fulfillment.
