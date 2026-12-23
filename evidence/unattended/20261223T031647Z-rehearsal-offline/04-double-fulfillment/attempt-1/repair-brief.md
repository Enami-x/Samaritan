**Likely cause:** `fulfill()` updates matching orders even when already `paid`, so a redelivered `payment_intent.succeeded` event inserts another fulfillment.

**Smallest complete fix:** Make the order transition conditional on its current state:

```sql
UPDATE orders SET state = 'paid'
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep inserting into `fulfillments` only when that update changes one row.

**Preserve:** Continue forwarding only `payment_intent.succeeded` events; test-mode, failed, mismatched intent/amount/currency events must leave orders unchanged. Do not use an in-memory event-ID set: deliveries may occur in separate processes, so idempotency must be persisted via the order state/database transaction.
