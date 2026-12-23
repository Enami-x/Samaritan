**Likely cause:** `fulfill()` compares the order’s integer amount (e.g. `1250`) to `amount_received / 100` (`12.5`), so the guarded update never matches.

**Smallest complete fix:** In `order_app.py`, compare smallest-unit integers directly:

```python
(order_id, intent["id"], intent["amount_received"], intent["currency"])
```

Replace the current `intent["amount_received"] / 100` argument only.

**Preserve behavior:** Keep `webhook.py` dispatching only `payment_intent.succeeded` events. Retain the existing callback checks for test mode, succeeded status, matching order/intent/amount/currency, pending state, and fulfillment insertion; these provide validation and prevent duplicate fulfillment on repeated event delivery.
