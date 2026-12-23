**Likely cause:** `fulfill()` updates matching orders even when already `paid`, so a redelivered `payment_intent.succeeded` event inserts another fulfillment row.

**Smallest complete fix:** In `order_app.py`, make the order transition conditional on its current state:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep inserting the fulfillment only when that `UPDATE` changes a row.

**Preserve:**  
- `webhook.py` should continue forwarding only `payment_intent.succeeded`.  
- The callback must continue rejecting live-mode, non-succeeded, and mismatched intent/amount/currency events.  
- Duplicate deliveries must become no-ops after the first successful pending→paid transition.
