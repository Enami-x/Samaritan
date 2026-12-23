**Likely cause:** `fulfill()` reads `intent["amount"]`, but normalized PaymentIntent events provide `amount_received`. This raises `KeyError` before validation/transaction completion.

**Smallest complete fix:** In `order_app.py`, change the amount comparison parameter from:

```python
intent["amount"]
```

to:

```python
intent["amount_received"]
```

No webhook parsing or signature work is needed; `webhook.py` already forwards only `payment_intent.succeeded` events.

**Preserve behavior:** Keep test-mode-only handling, successful-status checks, exact order ID/PaymentIntent/amount/currency matching, and the `state = 'pending'` update guard. That guard plus the fulfillment primary key ensures duplicate deliveries do not create another fulfillment. Invalid or mismatched events must leave the order pending without raising.
