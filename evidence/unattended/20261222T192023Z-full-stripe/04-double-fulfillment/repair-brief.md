**Likely cause:** `fulfill()` updates matching orders even when already `paid`, so duplicate Stripe deliveries insert another fulfillment.

**Smallest complete fix:** In `order_app.py`, make the update transition only pending orders:

```sql
WHERE id = ? AND intent = ? AND amount = ? AND currency = ? AND state = 'pending'
```

Keep the fulfillment insert conditional on `updated`, as it is now.

**Preserve:**  
- Only `payment_intent.succeeded` reaches fulfillment.  
- Test-mode-only behavior, PaymentIntent/order/amount/currency matching, and no-op handling for invalid or failed events.  
- Duplicate deliveries (same or different event IDs for an already-paid order) must not create another fulfillment.
