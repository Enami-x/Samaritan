import io
import json
import socket
import ssl
import unittest
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from unittest.mock import patch

from verifier.provider import ProofBlocked, StripeSandbox


TEST_KEY = "rk_test_NotAnActualKey"


class CutOff(io.BytesIO):
    """A response whose connection is lost while its body is being read."""

    def __init__(self, error):
        super().__init__()
        self.error = error

    def read(self, *_):
        raise self.error


class StripeTests(unittest.TestCase):
    def test_rejects_missing_live_publishable_and_whitespace_keys_before_network(self):
        with patch("verifier.provider.build_opener") as opener:
            for key in (None, "", "sk_live_value", "rk_live_value", "pk_test_value", "sk_test_value\n"):
                with self.subTest(key=key), self.assertRaises(ProofBlocked):
                    StripeSandbox(key)
            opener.assert_not_called()

    def test_allows_stripe_test_credential_prefixes(self):
        for key in (TEST_KEY, "sk_test_placeholder", "rkcs_test_placeholder"):
            with self.subTest(key=key):
                self.assertEqual(StripeSandbox(key).name, "stripe-sandbox")

    def test_capture_and_decline_send_only_synthetic_stimuli(self):
        payment = {"id": "pi_test123", "created": 1234, "livemode": False}
        order = {"id": "samaritan-order", "amount": 1250, "currency": "usd"}
        for declined in (False, True):
            stripe = StripeSandbox(TEST_KEY)
            with self.subTest(declined=declined), patch.object(stripe._opener, "open") as send:
                creation = io.BytesIO(json.dumps(payment).encode())
                confirmation = io.BytesIO(json.dumps(payment).encode())
                if declined:
                    confirmation = HTTPError("https://api.stripe.com", 402, "ignored", {},
                                             io.BytesIO(b'{"error":{"code":"card_declined"}}'))
                send.side_effect = [creation, confirmation]
                self.assertEqual(stripe.attempt(order, declined), ("pi_test123", 1234))
                create, confirm = [call.args[0] for call in send.call_args_list]
                self.assertEqual(create.full_url, "https://api.stripe.com/v1/payment_intents")
                self.assertEqual(confirm.full_url, create.full_url + "/pi_test123/confirm")
                self.assertIn(b"metadata%5Border_id%5D=samaritan-order", create.data)
                self.assertIn(b"allowed_payment_method_types%5B%5D=card", create.data.split(b"&"))
                self.assertEqual(create.get_header("Stripe-version"), "2026-09-30.endive")
                self.assertEqual(create.get_header("Authorization"), f"Bearer {TEST_KEY}")
                card = b"pm_card_visa_chargeDeclined" if declined else b"pm_card_visa"
                self.assertEqual(confirm.data, b"payment_method=" + card)
                self.assertNotEqual(create.get_header("Idempotency-key"), confirm.get_header("Idempotency-key"))

    def test_events_match_intent_and_follow_pagination(self):
        stripe = StripeSandbox(TEST_KEY)
        event_type = "payment_intent.succeeded"
        other = {"id": "evt_other", "type": event_type, "livemode": False,
                 "data": {"object": {"id": "pi_other"}}}
        wanted = {**other, "id": "evt_wanted", "data": {"object": {"id": "pi_wanted"}}}
        fields = {"type": event_type, "created[gte]": 1234, "limit": 100}
        with patch.object(stripe, "_request", side_effect=[
            {"data": [other], "has_more": True}, {"data": [wanted], "has_more": False},
        ]) as send:
            self.assertEqual(stripe.event(("pi_wanted", 1234), event_type), wanted)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args.args, ("GET", "/v1/events", {**fields, "starting_after": "evt_other"}))

    def test_readback_fetches_intent_and_filters_charges(self):
        stripe = StripeSandbox(TEST_KEY)
        intent = {"id": "pi_wanted"}
        charges = {"data": [], "has_more": False}
        with patch.object(stripe, "_request", side_effect=[intent, charges]) as send:
            self.assertEqual(stripe.readback(("pi_wanted", 1234)), (intent, charges))
        self.assertEqual([call.args for call in send.call_args_list], [
            ("GET", "/v1/payment_intents/pi_wanted"),
            ("GET", "/v1/charges", {"payment_intent": "pi_wanted", "limit": 2}),
        ])

    def test_errors_are_blocked_and_do_not_disclose_credential(self):
        for error in (URLError(TEST_KEY), HTTPError("https://api.stripe.com", 403, TEST_KEY, {}, io.BytesIO()),
                      HTTPError("https://api.stripe.com", 402, TEST_KEY, {}, io.BytesIO(b"not JSON"))):
            stripe = StripeSandbox(TEST_KEY)
            with self.subTest(error_type=type(error)), patch.object(stripe._opener, "open", side_effect=error):
                with self.assertRaises(ProofBlocked) as caught:
                    stripe._request("POST", "/v1/payment_intents", {}, idempotency_key="test", decline=True)
                self.assertNotIn(TEST_KEY, str(caught.exception))

    def test_connection_lost_during_a_request_is_blocked(self):
        def error_page(code):
            return HTTPError("https://api.stripe.com", code, "ignored", {}, CutOff(socket.timeout()))

        for name, outcome in (
            ("no reply", socket.timeout(TEST_KEY)), ("secure connection cut", ssl.SSLError(TEST_KEY)),
            ("reply cut short", CutOff(IncompleteRead(TEST_KEY.encode()))), ("reply stalled", CutOff(socket.timeout())),
            ("error page cut short", error_page(500)), ("decline that cannot be read", error_page(402)),
        ):
            stripe = StripeSandbox(TEST_KEY)
            with self.subTest(name), patch.object(stripe._opener, "open", side_effect=[outcome]):
                with self.assertRaises(ProofBlocked) as caught:
                    stripe._request("POST", "/v1/payment_intents", {}, idempotency_key="test", decline=True)
                self.assertNotIn(TEST_KEY, str(caught.exception))

    def test_provider_error_exposes_code_and_parameter_not_message(self):
        stripe = StripeSandbox(TEST_KEY)
        response = {"error": {"type": "invalid_request_error", "code": "parameter_unknown",
                              "param": "payment_method_types[0]", "message": TEST_KEY}}
        error = HTTPError("https://api.stripe.com", 400, "ignored", {},
                          io.BytesIO(json.dumps(response).encode()))
        with patch.object(stripe._opener, "open", side_effect=error):
            with self.assertRaises(ProofBlocked) as caught:
                stripe._request("POST", "/v1/payment_intents", {}, idempotency_key="test")
        reason = str(caught.exception)
        self.assertIn("code=parameter_unknown", reason)
        self.assertIn("param=payment_method_types[0]", reason)
        self.assertNotIn(TEST_KEY, reason)

    def test_live_intent_never_gets_confirmed(self):
        stripe = StripeSandbox(TEST_KEY)
        with patch.object(stripe, "_request", return_value={"id": "pi_test", "livemode": True}) as send:
            with self.assertRaises(ProofBlocked):
                stripe.attempt({"id": "demo", "amount": 1250, "currency": "usd"}, False)
        send.assert_called_once()
