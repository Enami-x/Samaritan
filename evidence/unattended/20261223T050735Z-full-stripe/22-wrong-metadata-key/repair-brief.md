**Likely cause:** `fulfill()` reads `intent["metadata"].get("orderId")`, but normalized Stripe events provide `metadata.order_id`. The order lookup therefore uses `None`, so no pending order is updated.

**Smallest complete fix:** In `order_app.py`, change:

```python
order_id = intent["metadata"].get("orderId")
```

to:

```python
order_id = intent["metadata"].get("order_id")
```

No `webhook.py` change is needed; it already forwards only `payment_intent.succeeded` events.

**Preserve behavior:** Continue ignoring live-mode, non-succeeded, and nonmatching intent/amount/currency events. Preserve the pending-state update plus fulfillment insert so duplicate deliveries cannot fulfill an order twice.
