**Likely cause:** `fulfill()` compares `intent["amount_received"] / 100` to the order amount. Orders store minor units (`1250`), while the division produces `12.5`, so the update never matches.

**Smallest complete fix:** In `order_app.py`, compare the integer amount directly:

```python
(order_id, intent["id"], intent["amount_received"], intent["currency"])
```

Replace the current `intent["amount_received"] / 100` value in the `UPDATE` parameters.

**Preserve behavior:** Keep `webhook.py` dispatching only `payment_intent.succeeded`. Keep the existing callback checks for test mode, succeeded status, matching order/PaymentIntent/amount/currency, and pending state. The pending-state update must remain so repeated delivery of the same event cannot create another fulfillment.
