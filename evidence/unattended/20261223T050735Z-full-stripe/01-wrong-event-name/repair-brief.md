**Likely cause:** `webhook.py` listens for the nonexistent/wrong event type `payment_intent.success`; Stripe sends `payment_intent.succeeded`, so successful payments never reach `fulfill`.

**Smallest complete fix:** Change the event-type comparison in `on_event`:

```python
def on_event(event, fulfill):
    if event["type"] == "payment_intent.succeeded":
        fulfill(event)
```

**Preserve:** Do not call `fulfill` for failed or unrelated events. Leave test/live-mode filtering, successful-status validation, order intent/amount/currency matching, state transition, transaction handling, and duplicate-event protection to the provided `fulfill` callback.
