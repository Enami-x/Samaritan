**Likely cause:** `order_app.fulfill()` reads `intent["amount"]`, but normalized PaymentIntent events provide `amount_received`. Every eligible success event therefore raises `KeyError`, causing retries and preventing fulfillment.

**Smallest complete fix:** In `webhook.py`, for `payment_intent.succeeded`, pass `fulfill` a copied/adapted event whose `data.object.amount` is populated from `data.object.amount_received`. Do not mutate the incoming event.

**Preserve behavior:**
- Ignore non-`payment_intent.succeeded` events.
- Let the callback continue enforcing test mode, succeeded status, matching order/intent/amount/currency, transactional state changes, and duplicate protection.
- Invalid or mismatched events must return without changing the order or creating fulfillments.
