**Likely cause:** `fulfill()` reads `metadata.orderId`, but normalized Stripe events provide `metadata.order_id`. The lookup returns `None`, so the guarded update affects no order without raising an error.

**Smallest complete fix:** In `order_app.py`, change:

```python
order_id = intent["metadata"].get("orderId")
```

to:

```python
order_id = intent["metadata"].get("order_id")
```

**Preserve behavior:** Keep `webhook.py` dispatching only `payment_intent.succeeded` events to `fulfill`. Retain the existing test-mode, succeeded-status, intent, amount, currency, pending-state, and single-fulfillment protections so invalid or duplicate deliveries leave orders unchanged.
