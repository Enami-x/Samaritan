**Likely cause:** `webhook.on_event` forwards every `payment_intent.*` event to fulfillment, including `payment_intent.payment_failed`. Also, `fulfill` verifies intent and currency but not `amount_received`, so short or excess payments can mark orders paid.

**Smallest complete fix:**
1. In `webhook.py`, call `fulfill(event)` only when:
   ```python
   event["type"] == "payment_intent.succeeded"
   ```
   Ignore all other event types, including `payment_intent.payment_failed`.

2. In `order_app.py`’s `fulfill` update predicate, require the received amount to equal the stored order amount:
   ```sql
   AND amount = ?
   ```
   and pass `intent["amount_received"]` as that parameter. Keep the existing order ID, PaymentIntent ID, currency, and pending-state checks.

**Behavior to preserve:**
- Ignore live-mode events (`livemode is not False`).
- Leave orders unchanged for unknown orders, mismatched intent/currency/amount, or non-succeeded payment events.
- Fulfill only once: retain `state = 'pending'` in the atomic update and insert a fulfillment only when that update succeeds, so duplicate deliveries do not create another fulfillment.
- Invalid/nonmatching events should be ignored rather than raising, to avoid unnecessary webhook retries.
