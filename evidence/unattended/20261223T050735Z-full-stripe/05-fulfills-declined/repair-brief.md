**Likely cause:** `webhook.on_event` forwards every `payment_intent.*` event, including failures, to fulfillment. Also, `order_app.fulfill` does not compare `amount_received` to the order amount, so under/overpayments are marked paid.

**Smallest complete fix:**
1. In `webhook.py`, call `fulfill(event)` only when all are true:
   - `event["type"] == "payment_intent.succeeded"`
   - `event["livemode"] is False`
   - `event["data"]["object"]["status"] == "succeeded"`
2. In `order_app.py`’s `fulfill`, add an amount predicate to the existing `UPDATE`:
   - `AND amount = ?`
   - Bind `intent["amount_received"]`.

**Behavior to preserve:**
- Keep matching by order ID, PaymentIntent ID, and currency.
- Ignore live-mode, unknown, mismatched, failed, short, and excess-payment events without changing the order.
- Preserve idempotency: repeated successful event deliveries must not create another fulfillment. The existing `state = 'pending'` condition and fulfillment primary key support this.
- Do not raise for irrelevant valid events; raising causes Stripe retries.
