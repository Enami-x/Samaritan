**Likely cause:** `webhook.py` forwards every `payment_intent.*` event, including failures, and `fulfill()` does not verify `amount_received`. This lets failed or wrong-amount intents mark orders paid.

**Smallest complete fix:**
- In `webhook.py`, call `fulfill(event)` only when:
  - `event["type"] == "payment_intent.succeeded"`, and
  - `event["data"]["object"]["status"] == "succeeded"`.
- In `order_app.py`’s `fulfill()` SQL `UPDATE`, require `amount = intent["amount_received"]` in addition to the existing order ID, PaymentIntent ID, currency, and pending-state checks.

**Behavior to preserve:**
- Ignore non-success, live-mode, unknown-order, intent-mismatch, currency-mismatch, and amount-mismatch events without changing the order.
- Keep fulfillment idempotent: duplicate successful events must not create another fulfillment; the existing `state = 'pending'` condition and fulfillment primary key support this.
- Continue using the provided authenticated normalized event and `fulfill` callback; do not add webhook-signature or payment-creation logic.
