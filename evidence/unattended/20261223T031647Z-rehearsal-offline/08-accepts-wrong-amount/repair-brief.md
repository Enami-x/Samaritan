**Likely cause:** `fulfill()` matches order ID, PaymentIntent ID, and currency, but never verifies `amount_received` equals the order amount. Thus both underpayments and overpayments can mark an order paid.

**Smallest complete fix:** In `order_app.py`, add an exact amount comparison to the guarded `UPDATE`:

```sql
AND amount = ?
```

and bind `intent["amount_received"]` with the other parameters. Keep this check inside the existing transactional update so invalid amounts leave the order pending and create no fulfillment.

**Preserve behavior:** Continue dispatching only `payment_intent.succeeded` in `webhook.py`; preserve test-mode-only handling, succeeded-status validation, intent/order/currency matching, unknown-order no-ops, and duplicate-event idempotency via `state = 'pending'` and the fulfillment record. Do not treat an amount greater than the order total as valid; require exact equality.
