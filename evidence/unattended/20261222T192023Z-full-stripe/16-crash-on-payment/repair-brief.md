**Likely cause:** `fulfill()` reads `data.object.amount`, but Stripe’s normalized PaymentIntent provides `amount_received`. Passing the event unchanged raises `KeyError`, so successful and invalid events retry/crash.

**Smallest complete fix:** In `webhook.py`, for `payment_intent.succeeded`, pass a copied/adapted event to `fulfill` whose `data.object.amount` is populated from `data.object.amount_received`. Do not mutate the caller’s event.

**Preserve behavior:**  
- Ignore non-success event types.  
- Let `fulfill` retain ownership of test-mode/status filtering, order/intent/amount/currency validation, state updates, and idempotency.  
- Invalid or duplicate events must leave order and fulfillment state unchanged and must not raise.
