**Likely cause:** Duplicate `payment_intent.succeeded` deliveries re-run `fulfill()`. The order update succeeds even when already `paid`, then insertion of the second fulfillment hits `UNIQUE fulfillments.order_id`, raising and causing Stripe retries.

**Smallest complete fix:** Make fulfillment conditional on a pending order. In `order_app.py`, add `AND state = 'pending'` to the `UPDATE orders` query. Only insert a fulfillment when that conditional update changed one row.

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

**Preserve behavior:** Continue invoking fulfillment only for `payment_intent.succeeded`; ignore non-test-mode, non-succeeded, and mismatched intent/amount/currency events. A repeated event—or another successful event for an already paid order—must return cleanly without creating another fulfillment or raising an error.
