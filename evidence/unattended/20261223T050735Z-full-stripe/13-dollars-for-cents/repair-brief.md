**Likely cause:** `fulfill()` compares `intent["amount_received"] / 100` to `orders.amount`. Orders store smallest currency units (`1250`), so a successful $12.50 intent compares `12.5` to `1250` and never updates.

**Smallest complete fix:** In `order_app.py`, compare the raw integer amount:

```diff
- (order_id, intent["id"], intent["amount_received"] / 100, intent["currency"]),
+ (order_id, intent["id"], intent["amount_received"], intent["currency"]),
```

**Preserve behavior:** Keep `webhook.py` forwarding only `payment_intent.succeeded` events. Retain `fulfill()` safeguards: ignore live-mode and non-succeeded events, require matching order ID/PaymentIntent/amount/currency, transition only `pending` orders, and insert fulfillment only after a successful state update so duplicate event deliveries remain idempotent.
