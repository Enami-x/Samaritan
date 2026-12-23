**Likely cause:** `fulfill()` verifies intent ID and currency but not `amount_received`, so any successful PaymentIntent for the correct order/intent/currency marks it paid, including underpayments and overpayments.

**Smallest complete fix:** In `order_app.py`, add an exact amount comparison to the conditional `UPDATE` and bind `intent["amount_received"]`:

```sql
AND amount = ?
```

with parameters:

```python
(order_id, intent["id"], intent["currency"], intent["amount_received"])
```

**Preserve behavior:**  
- Only handle `payment_intent.succeeded`; ignore other event types/statuses.  
- Ignore live-mode events in this sandbox.  
- Leave orders unchanged for unknown orders or mismatched intent, currency, or amount.  
- Keep the conditional pending-to-paid update so repeated events cannot create another fulfillment.  
- Do not raise for invalid/non-matching events; returning normally avoids unnecessary webhook retries.
