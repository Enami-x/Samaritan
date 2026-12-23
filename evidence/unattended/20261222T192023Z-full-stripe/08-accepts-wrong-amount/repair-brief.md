**Likely cause:** `fulfill()` matches order ID, PaymentIntent, and currency but never verifies `data.object.amount_received`. Therefore any successful payment in the correct currency can mark the order paid, including short or excess payments.

**Smallest complete fix:** In `order_app.py`, require an exact amount match in the conditional `UPDATE`:

```sql
AND amount = ?
```

Pass `intent["amount_received"]` as the corresponding parameter. Keep this check in the existing atomic `UPDATE`, before inserting the fulfillment record.

**Preserve behavior:**  
- Only dispatch `payment_intent.succeeded`.  
- Ignore live-mode and non-succeeded events.  
- Leave orders unchanged for unknown orders or mismatched intent, currency, or amount (both short and excess).  
- Preserve idempotency: a paid order must not create another fulfillment on duplicate delivery.
