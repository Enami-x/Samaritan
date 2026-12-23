**Likely cause:** `order_app.fulfill()` validates `intent["amount"]`, but normalized Stripe events expose `amount_received`. Calling it unchanged raises `KeyError: 'amount'`, so successful events fail and are retried.

**Smallest complete fix:** In `webhook.py`, before calling `fulfill` for `payment_intent.succeeded`, create an adapted copy of the event whose `data.object.amount` is populated from `data.object.amount_received`. Do not mutate the input event.

**Preserve behavior:**
- Ignore non-`payment_intent.succeeded` events.
- Let `fulfill` retain ownership of test-mode, status, order/intent, amount, currency, transaction, and idempotency checks.
- A matching test-mode succeeded event should mark the order paid once; duplicate delivery must not create another fulfillment.
- Mismatched/unknown payments must leave the order pending without crashing.
