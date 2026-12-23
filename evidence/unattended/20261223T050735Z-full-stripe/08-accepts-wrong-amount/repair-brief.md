**Likely cause:** `fulfill()` verifies order ID, PaymentIntent ID, currency, pending state, and payment success, but its `UPDATE` predicate does not compare the order total with Stripe’s `amount_received`. As a result, both underpayments and overpayments transition the order to `paid` and create a fulfillment.

**Smallest complete fix:** In `order_app.py`, require an exact amount match in the conditional order update.

```python
updated = db.execute(
    """UPDATE orders SET state = 'paid'
       WHERE id = ? AND intent = ? AND currency = ?
       AND amount = ?
       AND state = 'pending'""",
    (order_id, intent["id"], intent["currency"], intent["amount_received"]),
).rowcount
```

Use exact integer equality; amounts are in the currency’s smallest unit. Do not accept either short or excess amounts.

**Behavior to preserve:**
- Continue dispatching only `payment_intent.succeeded` events in `webhook.py`.
- Ignore live-mode events and non-`succeeded` PaymentIntents.
- Leave the order unchanged for unknown orders, wrong PaymentIntent, wrong currency, or wrong amount.
- Preserve idempotency: duplicate events must not create another fulfillment. The existing `state = 'pending'` condition and single fulfillment row already support this.
- Invalid/nonmatching events should return without raising so Stripe does not repeatedly redeliver them.
