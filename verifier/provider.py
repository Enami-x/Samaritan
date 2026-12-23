"""Test-only Stripe transport. Never pass Stripe secrets to the fixture."""

import json
import re
import time
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ProofBlocked(Exception):
    """The verifier could not obtain evidence, not a behavior failure."""


def stripe_error_details(error):
    """Include only structured identifiers, never Stripe's raw error message."""
    if not isinstance(error, dict):
        return ""
    parts = []
    for name in ("type", "code", "param"):
        value = error.get(name)
        if (isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_.\[\]]{0,79}", value)
                and not re.search(r"(?:_test_|_live_|_secret_)", value)):
            parts.append(f"{name}={value}")
    return f" ({', '.join(parts)})" if parts else ""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class StripeSandbox:
    name = "stripe-sandbox"

    def __init__(self, key):
        if not key:
            raise ProofBlocked("Set STRIPE_SECRET_KEY to an authorized Stripe sandbox key.")
        if not re.fullmatch(r"(?:sk|rk|rkcs)_test_[A-Za-z0-9_-]+", key):
            raise ProofBlocked("Refusing credentials other than Stripe sandbox secret keys.")
        self._key = key
        self._opener = build_opener(NoRedirect())

    def _request(self, method, path, fields=None, *, idempotency_key=None, decline=False):
        url = "https://api.stripe.com" + path
        data = None
        headers = {
            "Authorization": f"Bearer {self._key}",
            "Stripe-Version": "2026-09-30.endive",
        }
        if method == "POST":
            headers["Idempotency-Key"] = idempotency_key
            data = urlencode(fields).encode("ascii")
        elif fields:
            url += "?" + urlencode(fields)
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=10) as response:
                payload = json.load(response)
            if decline:
                raise ProofBlocked("Stripe did not decline the designated test payment method.")
            if isinstance(payload, dict):
                return payload
        except HTTPError as exc:
            with exc:
                try:
                    error = json.load(exc)["error"]
                except (ValueError, KeyError, TypeError, OSError, HTTPException):
                    error = None
            if decline and exc.code == 402 and isinstance(error, dict) and error.get("code") == "card_declined":
                return None
            details = stripe_error_details(error)
            hint = " Check sandbox key permissions." if exc.code in (401, 403) else ""
            raise ProofBlocked(f"Stripe {method} {path} returned HTTP {exc.code}{details}.{hint}") from None
        except (OSError, HTTPException):  # Also a connection lost mid-request, which urllib does not wrap.
            raise ProofBlocked(f"Cannot reach Stripe for {method} {path}.") from None
        except (ValueError, TypeError):
            pass
        raise ProofBlocked(f"Unexpected Stripe response for {method} {path}.")

    def attempt(self, order, declined):
        intent = self._request(
            "POST", "/v1/payment_intents",
            {"amount": order["amount"], "currency": order["currency"],
             "allowed_payment_method_types[]": "card", "metadata[order_id]": order["id"]},
            idempotency_key=order["id"] + "-create",
        )
        intent_id = intent.get("id", "")
        created = intent.get("created")
        if (intent.get("livemode") is not False or not isinstance(intent_id, str)
                or not re.fullmatch(r"pi_[A-Za-z0-9]+", intent_id) or type(created) is not int):
            raise ProofBlocked("Stripe did not return a test PaymentIntent on creation.")
        card = "pm_card_visa_chargeDeclined" if declined else "pm_card_visa"
        self._request(
            "POST", f"/v1/payment_intents/{intent_id}/confirm", {"payment_method": card},
            idempotency_key=order["id"] + "-confirm", decline=declined,
        )
        return intent_id, created

    def event(self, payment, event_type):
        intent_id, created = payment
        end = time.monotonic() + 20
        while time.monotonic() < end:
            fields = {"type": event_type, "created[gte]": created, "limit": 100}
            for _ in range(3):
                page = self._request("GET", "/v1/events", fields)
                events = page["data"]
                for event in events:
                    if event["type"] == event_type and event["data"]["object"]["id"] == intent_id:
                        if event.get("livemode") is not False:
                            raise ProofBlocked("Stripe returned a non-test event; nothing was delivered.")
                        return event
                if not page["has_more"] or not events:
                    break
                fields["starting_after"] = events[-1]["id"]
            time.sleep(1)
        raise ProofBlocked(f"Stripe did not return {event_type} for {intent_id} in time.")

    def readback(self, payment):
        intent_id, _ = payment
        intent = self._request("GET", f"/v1/payment_intents/{intent_id}")
        charges = self._request("GET", "/v1/charges", {"payment_intent": intent_id, "limit": 2})
        return intent, charges
