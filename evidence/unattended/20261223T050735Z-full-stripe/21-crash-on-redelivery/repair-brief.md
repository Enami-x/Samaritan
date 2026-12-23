**Likely cause:** Re-delivered or duplicate `payment_intent.succeeded` events re-run `fulfill()`. Its `UPDATE` still reports a matched row after the order is already `paid`, so it attempts a second insert into `fulfillments`, violating the one-fulfillment-per-order constraint and causing Stripe retries.

**Smallest complete fix:** Make fulfillment transition-only. In `order_app.py`, require the order to still be pending in the update:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ? AND state = 'pending'
```

Keep the fulfillment insert conditional on that update’s row count, as it already is.

**Behavior to preserve:**
- `webhook.py` should continue to call `fulfill` only for `payment_intent.succeeded`.
- Fulfill sandbox (`livemode == false`) events only; ignore live-mode and non-success events.
- Require matching order ID, PaymentIntent ID, received amount, and currency.
- A duplicate event, including a distinct event ID for an already-paid intent, must be a successful no-op: no second fulfillment and no exception.
