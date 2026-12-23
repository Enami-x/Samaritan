**Likely cause:** `order_app.fulfill()` reads `metadata["orderId"]`, but normalized Stripe events provide `metadata.order_id`. The lookup returns `None`, so the guarded order update matches nothing and the order remains pending.

**Smallest complete fix:** In `order_app.py`, change:
```python
order_id = intent["metadata"].get("orderId")
```
to:
```python
order_id = intent["metadata"].get("order_id")
```

**Preserve behavior:** Keep `webhook.py` forwarding only `payment_intent.succeeded` events. Retain the callback’s existing protections: ignore live-mode and non-succeeded events, require matching order PaymentIntent/amount/currency, update only pending orders, and create at most one fulfillment so duplicate deliveries are harmless.
