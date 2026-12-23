**Likely cause:** Duplicate successful events re-run the unconditional order update, then attempt a second fulfillment insert. `fulfillments.order_id` is unique, so SQLite raises and Stripe retries.

**Smallest complete fix:** In `order_app.py`, make the paid-state transition conditional on the order still being pending:

```sql
AND state = 'pending'
```

in the existing `UPDATE orders ... WHERE ...` query. Keep the fulfillment insert conditional on a successful update.

**Preserve behavior:**  
- Accept only test-mode (`livemode is False`) `payment_intent.succeeded` events whose intent status is `succeeded`.  
- Continue matching order ID, PaymentIntent ID, received amount, and currency before changing state.  
- Ignore invalid, live-mode, failed, mismatched, unknown, and duplicate events without raising or creating another fulfillment.  
- Do not invert the `livemode` condition; the prior rejected change incorrectly accepted live-mode events and rejected valid test events.
