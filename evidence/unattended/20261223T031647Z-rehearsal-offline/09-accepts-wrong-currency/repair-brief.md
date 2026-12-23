**Likely cause:** `fulfill()` validates order ID, PaymentIntent ID, amount, state, test mode, and succeeded status, but its SQL update does not validate `intent["currency"]` against `orders.currency`. A successful non-USD intent can therefore mark a USD order paid.

**Smallest complete fix:** In `order_app.py`, add currency to the conditional `UPDATE` and bind the event currency:

```python
WHERE id = ? AND intent = ? AND amount = ? AND currency = ?
  AND state = 'pending'
```

Pass `intent["currency"]` as the corresponding parameter.

**Behavior to preserve:** Keep `webhook.py` dispatching only `payment_intent.succeeded` events. Invalid/mismatched events—including currency mismatches—must return without changing the order or creating a fulfillment. Retain the existing `state = 'pending'` guard so duplicate deliveries cannot fulfill an order twice.
