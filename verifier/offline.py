"""In-memory test double. This does not query or emulate a Stripe account."""

from copy import deepcopy


class OfflineProvider:
    name = "offline-test-double"

    def __init__(self):
        self._payments = {}

    def attempt(self, order, declined):
        intent_id = "pi_offline_" + order["id"]
        amount = order["amount"]
        currency = order["currency"]
        charge_id = "ch_offline_" + order["id"]
        intent = {
            "id": intent_id, "livemode": False, "metadata": {"order_id": order["id"]},
            "status": "requires_payment_method" if declined else "succeeded",
            "amount": amount, "currency": currency, "amount_received": 0 if declined else amount,
            "latest_charge": charge_id,
            "last_payment_error": {"code": "card_declined"} if declined else None,
        }
        charge = {
            "id": charge_id, "payment_intent": intent_id, "livemode": False,
            "status": "failed" if declined else "succeeded", "paid": not declined,
            "amount": amount, "currency": currency, "captured": not declined,
            "amount_captured": 0 if declined else amount,
        }
        event = {
            "id": "evt_offline_" + order["id"], "livemode": False,
            "type": "payment_intent.payment_failed" if declined else "payment_intent.succeeded",
            "data": {"object": intent},
        }
        self._payments[intent_id] = (intent, {"data": [charge], "has_more": False}, event)
        return intent_id, 0

    def event(self, payment, event_type):
        event = self._payments[payment[0]][2]
        if event["type"] != event_type:
            raise ValueError("wrong event type requested from test double")
        return deepcopy(event)

    def readback(self, payment):
        return deepcopy(self._payments[payment[0]][:2])
