**Likely cause:** `fulfill()` validates order ID, PaymentIntent ID, and amount, but not currency. A same-amount non-USD PaymentIntent can therefore update a USD order to `paid`.

**Smallest complete fix:** In `order_app.py`, add currency to the conditional `UPDATE` predicate and bind `intent["currency"]`:

```sql
AND currency = ?
```

Pass the event currency alongside `order_id`, intent ID, and `amount_received`.

**Preserve behavior:**  
- Continue dispatching only `payment_intent.succeeded` events in `webhook.py`.  
- Keep ignoring live-mode events and non-`succeeded` PaymentIntents.  
- Leave orders unchanged for unknown orders, mismatched intent/amount/currency, and failed events.  
- Retain the pending-state update plus fulfillment primary key behavior so duplicate deliveries do not fulfill twice.
