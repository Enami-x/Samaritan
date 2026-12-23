**Likely cause:** `fulfill()` compares Stripe’s integer `amount_received` after dividing by 100, while orders store amounts in smallest currency units (e.g. `1250`). The comparison fails, leaving valid paid orders pending.

**Smallest complete fix:** In `order_app.py`, pass `intent["amount_received"]` directly to the SQL update; remove `/ 100`.

```python
(order_id, intent["id"], intent["amount_received"], intent["currency"])
```

**Preserve behavior:** Keep fulfillment limited to test-mode (`livemode is False`) successful PaymentIntents, and retain the existing order ID, PaymentIntent ID, amount, currency, and `pending` state checks. Preserve the state transition guard so duplicate event deliveries do not create another fulfillment. `webhook.py` already correctly dispatches only `payment_intent.succeeded` events.
