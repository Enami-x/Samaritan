**Likely cause:** Stripe can redeliver the same success event. `fulfill()` updates an already-`paid` order again and inserts another fulfillment row on every delivery.

**Smallest complete fix:** In `order_app.py`, make the state transition conditional on a pending order:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ? AND state = 'pending'
```

Keep the fulfillment insert conditional on `updated`, as it is now. This makes the first valid delivery transition and fulfill the order; retries update zero rows and create no additional fulfillment.

**Preserve:** Continue dispatching only `payment_intent.succeeded` in `webhook.py`. Preserve the existing callback checks for test mode only, succeeded status, matching order/intent/amount/currency, and transactional database behavior.
