"""Criteria shared by the broken and fixed versions; no fixture imports."""


def check(name, passed, observed):
    return {"check": name, "passed": passed, "observed": observed}


def authenticated_event(raw):
    """Project a fetched Stripe event onto the app's contract; exclude client_secret."""
    intent = raw["data"]["object"]
    return {
        "id": raw["id"], "type": raw["type"], "livemode": raw["livemode"],
        "data": {"object": {
            "id": intent["id"], "status": intent["status"], "currency": intent["currency"],
            "amount_received": intent["amount_received"],
            "metadata": {"order_id": intent["metadata"].get("order_id")},
        }},
    }


def event_matches(event, order, event_type, status, amount):
    intent = event["data"]["object"]
    return (
        event["livemode"] is False and event["type"] == event_type
        and isinstance(event["id"], str) and event["id"].startswith("evt_")
        and intent["id"] == order["intent"] and intent["status"] == status
        and intent["metadata"]["order_id"] == order["id"]
        and intent["amount_received"] == amount and intent["currency"] == order["currency"]
    )


def app_matches(state, order, status, fulfillment_events=(), orders=2):
    return state == {
        "order_count": orders,
        "order": [order["intent"], order["amount"], order["currency"], status],
        "fulfillment_events": list(fulfillment_events),
        "fulfillment_count": len(fulfillment_events),
    }


def provider_check(order, intent, ledger, *, declined):
    charges = ledger["data"]
    common_matches = (
        intent["id"] == order["intent"] and intent["livemode"] is False
        and intent["metadata"].get("order_id") == order["id"]
        and intent["amount"] == order["amount"] and intent["currency"] == order["currency"]
        and ledger["has_more"] is False
        and all(c["payment_intent"] == order["intent"] and c["livemode"] is False for c in charges)
    )
    if declined:
        name = "provider.decline"
        passed = (
            common_matches and intent["status"] == "requires_payment_method"
            and intent["amount_received"] == 0
            and (intent.get("last_payment_error") or {}).get("code") == "card_declined"
            and all(c["status"] == "failed" and c["paid"] is False and c["amount_captured"] == 0
                    for c in charges)
        )
    else:
        name = "provider.success"
        passed = (
            common_matches and intent["status"] == "succeeded"
            and intent["amount_received"] == order["amount"] and len(charges) == 1
            and charges[0]["id"] == intent["latest_charge"] and charges[0]["status"] == "succeeded"
            and charges[0]["paid"] is True and charges[0]["captured"] is True
            and charges[0]["amount"] == charges[0]["amount_captured"] == order["amount"]
            and charges[0]["currency"] == order["currency"]
        )
    return check(name, passed, {
        "intent": intent["id"], "status": intent["status"], "livemode": intent["livemode"],
        "amount_received": intent["amount_received"], "currency": intent["currency"],
        "charges": [{"id": c["id"], "status": c["status"], "captured": c["amount_captured"]}
                    for c in charges],
    })
