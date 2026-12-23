**Likely cause:** `fulfill()` matches order ID, PaymentIntent ID, and received amount, but omits currency. A same-amount non-USD PaymentIntent can therefore mark a USD order paid.

**Smallest complete fix:** In `order_app.py`, include currency in the conditional order update:

```python
WHERE id = ? AND intent = ? AND amount = ?
  AND currency = ?
  AND state = 'pending'
```

and pass `intent["currency"]` as the new parameter.

**Preserve behavior:** Continue dispatching only `payment_intent.succeeded` events; leave test-mode, non-succeeded, unknown, mismatched, and duplicate events as no-ops. Keep the existing transactional conditional update so an order is fulfilled at most once.
