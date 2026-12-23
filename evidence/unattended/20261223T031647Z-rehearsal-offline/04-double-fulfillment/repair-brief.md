**Likely cause:** `fulfill()` updates an already-paid order again on duplicate delivery, so each repeated `payment_intent.succeeded` inserts another fulfillment.

**Smallest complete fix:** In `order_app.py`, make the existing order update conditional on `state = 'pending'`:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep the fulfillment insert conditional on `updated`, as it is. This makes the state transition and fulfillment idempotent within the existing transaction.

**Preserve behavior:**
- Keep `event["livemode"] is not False` unchanged: this app accepts test-mode (`False`) events and rejects live-mode events.
- Keep `webhook.py` dispatching only `payment_intent.succeeded`.
- Continue ignoring failed payments and mismatched order, intent, amount, or currency.
- Do not use in-memory event-ID tracking; duplicate deliveries may occur in separate processes and require durable transactional idempotency.
