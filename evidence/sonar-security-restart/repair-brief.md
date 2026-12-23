Repair `webhook.py` event dispatch.

- **Likely cause:** The handler checks `payment_intent.success`, but Stripe emits `payment_intent.succeeded`. Successful events therefore never call `fulfill`, leaving matching orders `pending`.
- **Smallest fix:** Change the event-type comparison to exactly `payment_intent.succeeded`.
- **Preserve behavior:** Only call `fulfill(event)` for successful PaymentIntent events. Ignore failure/other event types. Do not add fulfillment logic, validation, or transaction handling here—`fulfill` already performs matching, amount checks, and idempotent database handling for duplicate deliveries.
