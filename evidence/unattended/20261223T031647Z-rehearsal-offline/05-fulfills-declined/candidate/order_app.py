"""Synthetic order app: initialize an order or consume an authenticated event."""

import json
import runpy
import sqlite3
import sys
from contextlib import closing


def initialize(db, order):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY, intent TEXT NOT NULL UNIQUE,
            amount INTEGER NOT NULL, currency TEXT NOT NULL, state TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS fulfillments (
            order_id TEXT PRIMARY KEY REFERENCES orders(id), event_id TEXT NOT NULL
        );
    """)
    db.execute(
        "INSERT INTO orders VALUES (?, ?, ?, ?, 'pending')",
        (order["id"], order["intent"], order["amount"], order["currency"]),
    )


def fulfill(db, event):
    if not isinstance(event, dict) or event.get("livemode") is not False:
        return
    try:
        intent = event["data"]["object"]
        order_id = intent["metadata"]["order_id"]
        intent_id = intent["id"]
        currency = intent["currency"]
        amount = intent["amount_received"]
        event_id = event["id"]
    except (KeyError, TypeError):
        return
    if (not all(isinstance(value, str) for value in (order_id, intent_id, currency, event_id))
            or type(amount) is not int or not -(2**63) <= amount < 2**63):
        return
    updated = db.execute(
        """UPDATE orders SET state = 'paid'
           WHERE id = ? AND intent = ? AND currency = ? AND amount = ?
           AND state = 'pending'""",
        (order_id, intent_id, currency, amount),
    ).rowcount
    if updated:
        db.execute("INSERT INTO fulfillments VALUES (?, ?)", (order_id, event_id))


def main():
    handler, action = sys.argv[1:]
    payload = json.load(sys.stdin)
    # The verifier runs this process in a fresh working directory for each proof.
    with closing(sqlite3.connect("orders.sqlite3")) as db, db:
        if action == "seed":
            initialize(db, payload)
        elif action == "deliver":
            dispatch = runpy.run_path(handler)["on_event"]
            dispatch(payload, lambda event: fulfill(db, event))
        else:
            raise ValueError("unknown action")


if __name__ == "__main__":
    main()
