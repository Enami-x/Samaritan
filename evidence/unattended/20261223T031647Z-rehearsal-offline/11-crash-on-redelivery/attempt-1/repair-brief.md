**Likely cause:** Duplicate `payment_intent.succeeded` deliveries re-run `fulfill()`. Its `UPDATE` matches already-`paid` orders, then the second `INSERT` violates `fulfillments.order_id` uniqueness, causing Stripe retries.

**Smallest complete fix:** Make fulfillment atomic and state-transition-based in `order_app.py`: update only matching orders still in `pending` state.

```sql
UPDATE orders SET state = 'paid'
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep the fulfillment insert conditional on that update affecting one row. A duplicate delivery then updates zero rows and performs no insert, returning successfully.

**Preserve behavior:** Continue dispatching only `payment_intent.succeeded`. Do not fulfill test-mode events, failed events, or events whose intent, order ID, received amount, or currency do not match. Do not suppress arbitrary database errors; only make already-processed successful events harmless.
