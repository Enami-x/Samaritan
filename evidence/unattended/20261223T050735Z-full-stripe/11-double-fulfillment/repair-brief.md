**Likely cause:** `fulfill()` updates an order already in `paid` state and SQLite still reports one updated row, so a replayed `payment_intent.succeeded` event inserts another fulfillment record.

**Smallest complete fix:** Make the paid-state transition conditional on the order still being pending, inside the existing transaction.

```python
updated = db.execute(
    """UPDATE orders SET state = 'paid'
       WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
         AND state = 'pending'""",
    (order_id, intent["id"], intent["amount_received"], intent["currency"]),
).rowcount
```

Keep the fulfillment insert conditional on `updated`, as it is now. The first valid event transitions the order and records one fulfillment; duplicate deliveries update zero rows and create no additional fulfillment.

**Preserve behavior:**
- Continue dispatching only `payment_intent.succeeded` in `webhook.py`.
- Continue fulfilling sandbox (`livemode is False`) events only.
- Preserve the existing PaymentIntent, order ID, amount, and currency checks.
- Do not use in-memory event deduplication; retries may arrive in later processes, so idempotency must rely on persisted order state.
