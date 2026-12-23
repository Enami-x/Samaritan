**Likely cause:** `fulfill()` updates matching orders even when already `paid`, so Stripe redelivery of the same `payment_intent.succeeded` event inserts a second fulfillment.

**Smallest complete fix:** Make the state transition conditional in `order_app.py`:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ? AND state = 'pending'
```

Keep the fulfillment insert conditional on `updated`, as it already is. This makes duplicate deliveries no-ops atomically within the existing transaction.

**Preserve:** Only pass `payment_intent.succeeded` events to `fulfill`; retain test-mode, succeeded-status, order ID, PaymentIntent ID, amount, and currency checks. Nonmatching or repeated events must leave the order and fulfillment records unchanged.
