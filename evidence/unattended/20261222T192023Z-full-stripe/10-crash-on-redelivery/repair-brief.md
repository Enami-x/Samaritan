**Likely cause:** Duplicate `payment_intent.succeeded` deliveries re-run `fulfill`. The order update still reports success after it is already `paid`, then the second `INSERT` into `fulfillments` violates its unique `order_id` constraint, causing a retryable webhook error.

**Smallest complete fix:** In `order_app.py`, make the paid-state update a one-time transition by requiring `state = 'pending'`:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ? AND state = 'pending'
```

Keep the fulfillment insert conditional on that update’s `rowcount`. Duplicate events (including distinct event IDs for the same PaymentIntent) will then be no-ops rather than errors.

**Preserve:**  
- `webhook.py` should continue forwarding only `payment_intent.succeeded`.  
- Keep test-mode, succeeded-status, order/intent/amount/currency validation in `fulfill`.  
- Mismatched or failed events must leave orders unchanged; do not add webhook signing or credential logic.
