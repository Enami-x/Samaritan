**Likely cause:** `fulfill()` reads `intent["metadata"].get("orderId")`, but normalized Stripe events provide `metadata.order_id`. The update therefore receives `None` and leaves orders pending.

**Smallest complete fix:** In `order_app.py`, change:

```python
order_id = intent["metadata"].get("orderId")
```

to:

```python
order_id = intent["metadata"].get("order_id")
```

No `webhook.py` change is needed; it already forwards only `payment_intent.succeeded` events.

**Preserve behavior:** Keep fulfillment restricted to test-mode succeeded intents and retain the existing order ID, PaymentIntent ID, received amount, currency, and `pending`-state checks. Preserve idempotency: duplicate event deliveries must not create another fulfillment or re-fulfill an already paid order.
