**Likely cause:** `fulfill()` updates already-paid orders, then attempts a second fulfillment insert. The unique `fulfillments.order_id` constraint raises, causing Stripe retries.

**Smallest complete fix:** In `order_app.py`, only transition pending orders:

```sql
UPDATE orders SET state = 'paid'
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Keep the fulfillment insert conditional on `updated`, as it is now. A duplicate delivery will then update zero rows and return successfully without inserting again.

**Preserve:** Continue dispatching only `payment_intent.succeeded` in `webhook.py`; retain the callback’s test-mode-only, succeeded-status, order/intent/amount/currency validation. Mismatched, failed, or live-mode events must remain no-ops.
