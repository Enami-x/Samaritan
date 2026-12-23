**Likely cause:** `fulfill()` compares `amount_received / 100` to the stored order amount. Orders and normalized Stripe amounts use smallest currency units (`1250`), so the comparison uses `12.5` and never matches.

**Smallest complete fix:** In `order_app.py`, compare the integer amount directly:

```python
(order_id, intent["id"], intent["amount_received"], intent["currency"])
```

Remove the `/ 100` conversion. No `webhook.py` change is needed; it already forwards only `payment_intent.succeeded` events.

**Preserve behavior:** Continue fulfilling only test-mode, succeeded PaymentIntents whose order ID, intent ID, amount, and currency match a pending order. Keep the pending-state update plus fulfillment insert so repeated event deliveries do not create duplicate fulfillments.
