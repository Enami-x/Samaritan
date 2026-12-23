**Likely cause:** `fulfill()` reads `intent["amount"]`, but normalized PaymentIntent events provide `amount_received`. Every succeeded test event therefore raises `KeyError`, causing retries and preventing fulfillment.

**Smallest complete fix:** In `order_app.py`, update the amount comparison in `fulfill()` to use `intent["amount_received"]`:

```python
(order_id, intent["id"], intent["amount_received"], intent["currency"])
```

**Preserve behavior:**  
- Only forward `payment_intent.succeeded` events from `webhook.py`.  
- Keep rejecting live-mode, non-succeeded, unknown-order, intent/amount/currency mismatch events without state changes.  
- Preserve idempotency: the existing `state = 'pending'` update condition ensures duplicate deliveries do not create another fulfillment.
