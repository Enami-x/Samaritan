**Likely cause:** `webhook.py` forwards every `payment_intent.*` event, including failed payments. The rejected prior fix narrowed the event type but still did not require `data.object.status == "succeeded"`, so a success-named event with an unsuccessful PaymentIntent was fulfilled. `order_app.py` also fails to compare `amount_received` to the order amount.

**Smallest complete fix:**
1. In `webhook.py`, call `fulfill(event)` only when:
   - `event["type"] == "payment_intent.succeeded"`, and
   - `event["data"]["object"]["status"] == "succeeded"`.
   Safely ignore malformed/non-dict events rather than raising.
2. In `order_app.py`, add `AND amount = ?` to the pending-order update and bind `intent["amount_received"]`. Keep the existing test-mode (`livemode is False`), order ID, intent ID, currency, and pending-state checks.

**Preserve behavior:**
- Ignore failed, non-success, live-mode, unknown, mismatched amount/currency/intent events without changing orders.
- Fulfill only after an exact successful PaymentIntent match.
- Preserve idempotency: retries/duplicate events must not create another fulfillment because only `pending` orders transition to `paid`.
