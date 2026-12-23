# Stripe PaymentIntent events

Stripe emits `payment_intent.succeeded` when a PaymentIntent completes successfully and `payment_intent.payment_failed` when a payment attempt fails. Fulfill only after a successful payment for the matching order. An event can be delivered more than once; handling the same event again must not fulfill an order again.

In this app, `order_app.py` passes an already-authenticated, normalized event and a `fulfill(event)` callback to the integration in `webhook.py`. The callback owns the order and amount checks and the database transaction. This assignment is about the event consumer, not how to sign a webhook or take payment credentials.

The normalized event has only these fields: `id`, `type`, `livemode`, and `data.object` with `id` (the PaymentIntent), `status`, `currency`, `amount_received` and `metadata.order_id`. Amounts are integers in the smallest currency unit, so USD 12.50 is `1250`. Test-mode events have `livemode` set to `false`. This app is the customer's sandbox deployment: it fulfills test-mode events and must ignore live-mode ones. An event that does not match the order's PaymentIntent, amount and currency must leave the order unchanged. A handler that raises an error makes Stripe deliver the event again.

References: [PaymentIntents](https://docs.stripe.com/payments/payment-intents), [Stripe events](https://docs.stripe.com/api/events/types), and [webhooks](https://docs.stripe.com/webhooks).
