**Likely cause:** `fulfill()` matches order ID, PaymentIntent, and currency but never verifies `data.object.amount_received`. Thus successful underpayments and overpayments mark the order paid.

**Smallest complete fix:** In `order_app.py`, require an exact amount match in the `UPDATE` guard:

```sql
AND amount = ?
```

Pass `intent["amount_received"]` with the existing query parameters.

**Preserve behavior:**  
- Only route `payment_intent.succeeded` events in `webhook.py`.  
- Keep rejecting live-mode, non-succeeded, wrong-order/intent/currency, and already-paid events without changing order state or creating fulfillment.  
- Retain idempotency: duplicate events must not create another fulfillment.  
- Do not fulfill for either short or excess payments; amounts must match exactly in smallest currency units.
