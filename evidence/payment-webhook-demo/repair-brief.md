Repair `webhook.py` event dispatch.

- Likely cause: it listens for `payment_intent.success`, but Stripe sends successful PaymentIntent events as `payment_intent.succeeded`. As a result, `fulfill(event)` is never called and the matching order remains `pending`.
- Smallest fix: change the success condition to:
  ```python
  if event["type"] == "payment_intent.succeeded":
      fulfill(event)
  ```
- Preserve behavior: only invoke fulfillment for successful PaymentIntent events. Do not add payment/order validation or duplicate-event handling here; `fulfill(event)` already owns validation, transactionality, and idempotency. Ignore failure and unrelated events.
