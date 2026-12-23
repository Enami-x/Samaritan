**Likely cause:** `fulfill()` matches order ID, PaymentIntent ID, and currency but never compares `amount_received` with the order amount, so short or excess successful payments mark orders paid.

**Smallest complete fix:** In `order_app.py`, add an exact amount predicate to the `UPDATE` and bind `intent["amount_received"]`:

```sql
AND amount = ?
```

Pass `intent["amount_received"]` with the existing query parameters. This must require equality, not merely `>=`.

**Preserve behavior:** Keep `webhook.on_event()` forwarding only `payment_intent.succeeded`; retain test-mode-only, succeeded-status, matching intent/currency, pending-state checks. Invalid or mismatched events must leave the order unchanged. Preserve the pending-to-paid conditional update and fulfillment insert so duplicate deliveries cannot fulfill twice.
