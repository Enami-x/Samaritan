**Likely cause:** `fulfill()` updates matching orders even when already `paid`; SQLite reports that as an updated row, so a redelivered `payment_intent.succeeded` inserts a second fulfillment.

**Smallest complete fix:** In `order_app.py`, make the order transition conditional on its current state:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep inserting the fulfillment only when that guarded update changes one row.

**Preserve:**  
- `webhook.py` should continue forwarding only `payment_intent.succeeded`.  
- Live-mode, failed, mismatched intent/amount/currency events must leave orders unchanged.  
- Do not raise on duplicate deliveries; they should become no-ops so Stripe does not retry.
