**Likely cause:** Contract mismatch on the order metadata key. Normalized Stripe events provide `data.object.metadata.order_id`, but `fulfill()` looks up `orderId`. The webhook calls `fulfill`, but it receives no matching order ID, so the order update affects zero rows.

**Smallest complete fix:** In `webhook.py`, for `payment_intent.succeeded` only, adapt the normalized event before calling `fulfill`: copy `metadata.order_id` into the callback’s expected `metadata.orderId` field (without mutating the original event).

**Preserve behavior:**
- Ignore all non-`payment_intent.succeeded` events.
- Let `fulfill()` retain ownership of test-mode, PaymentIntent/status, amount, currency, pending-state, and transaction checks.
- Do not add fulfillment logic or deduplication in the webhook; the callback/database transaction already makes repeated deliveries safe.
- If `order_id` is missing or does not match, leave the order unchanged.
