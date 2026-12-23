**Likely cause:** `fulfill()` updates an already-`paid` order again, so duplicate Stripe deliveries insert another fulfillment row.

**Smallest complete fix:** In `order_app.py`, make the order transition conditional on it still being pending:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep inserting into `fulfillments` only when that update changes a row.

**Preserve behavior:**  
- Handle only `payment_intent.succeeded` events.  
- Fulfill a matching successful test-mode PaymentIntent once.  
- Leave orders unchanged for live-mode, failed, mismatched intent/amount/currency, or repeated events.  
- Do not raise for duplicate deliveries; Stripe retries raised webhook handlers.
