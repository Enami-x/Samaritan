**Likely cause:** `fulfill()` validates order ID, PaymentIntent ID, and `amount_received`, but omits `currency`. A same-amount foreign-currency payment can therefore mark a USD order paid.

**Smallest complete fix:** In `order_app.py`, add currency to the `UPDATE orders` match:

```sql
WHERE id = ? AND intent = ? AND amount = ?
  AND currency = ?
  AND state = 'pending'
```

Pass `intent["currency"]` as the additional parameter.

**Preserve behavior:** Continue forwarding only `payment_intent.succeeded` events; ignore live-mode and non-succeeded payments; leave orders unchanged for unknown/mismatched IDs, amounts, or currencies; retain the pending-state guard and fulfillment insert so duplicate events do not create additional fulfillments.
