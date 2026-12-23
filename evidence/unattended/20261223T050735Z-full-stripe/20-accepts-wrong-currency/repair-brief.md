**Likely cause:** `fulfill()` validates order ID, PaymentIntent ID, and amount, but omits currency. A same-amount non-USD PaymentIntent can therefore mark a USD order paid.

**Smallest complete fix:** In `order_app.py`, add currency to the conditional order update:

```python
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
AND state = 'pending'
```

and pass `intent["currency"]` as the new bound parameter.

**Preserve behavior:** Keep `webhook.py` dispatching only `payment_intent.succeeded`; continue ignoring live-mode, unsuccessful, unknown/mismatched intent, wrong amount, and duplicate events. A currency mismatch must leave both the order and fulfillment records unchanged.
