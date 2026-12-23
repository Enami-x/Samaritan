Repair `webhook.py` event routing.

- **Likely cause:** The handler listens for `payment_intent.success`, but Stripe emits `payment_intent.succeeded`. Successful events are therefore ignored, leaving matching orders `pending`.
- **Smallest fix:** Change the exact event-type comparison to `payment_intent.succeeded`, then call `fulfill(event)` for that event.
- **Preserve behavior:** Do not fulfill on failed or unrelated event types. Keep fulfillment delegated to the provided callback so its existing order/amount validation, transaction handling, and duplicate-event idempotency remain intact.
