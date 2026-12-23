**Likely cause:** `order_app.py` compares stored integer minor-unit amounts (e.g. `1250`) to `intent["amount_received"] / 100` (`12.5`), so the order update never matches.

**Smallest complete fix:** In `fulfill`, compare integer minor units directly:

```python
(order_id, intent["id"], intent["amount_received"], intent["currency"])
```

Replace:

```python
intent["amount_received"] / 100
```

with:

```python
intent["amount_received"]
```

**Preserve behavior:** Keep consuming only `payment_intent.succeeded` events. Retain the existing test-mode, successful-status, order ID, PaymentIntent, amount, currency, and pending-state checks. Preserve the fulfillment insert only after a successful state update, which prevents duplicate event deliveries from fulfilling twice.
