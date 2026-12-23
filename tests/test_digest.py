import io
import json
import os
import smtplib
import ssl
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email import message_from_bytes, policy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from repair import digest
from repair.queue import Queue
from repair.unattended import REHEARSAL, Supervisor, main as unattended_main
from repair.workers import worker_env
from tests.test_page import DIED, PASSED, Balanced


MAIL = {"SAMARITAN_EMAIL_TO": "owner@example.com", "SAMARITAN_SMTP_USER": "sender@example.com",
        "SAMARITAN_SMTP_PASSWORD": "not-a-real-password"}


def recorded(directory):
    with Queue.open(directory) as queue:
        return digest.compose(queue, json.loads((directory / "plan.json").read_text()))


def bodies(message):
    return [message.get_body((kind,)).get_content() for kind in ("plain", "html")]


class DigestTests(unittest.TestCase):
    def test_trouble_comes_before_the_wins(self):
        message = recorded(PASSED)
        self.assertEqual(message["Subject"], "Samaritan run passed: 3 cases need you, 19 of 19 bugs fixed")
        for body in bodies(message):
            order = [body.lower().index(text) for text in ("3 cases need you", "waiting for the customer", "what went wrong",
                                                           "the worker was killed", "omega was unavailable for 10m",
                                                           "it died after 4h 15m", "19 of 19 fixed", "does not show")]
            self.assertEqual(order, sorted(order))
            self.assertIn("Cases 15 and 16 failed 7 times", body)
            self.assertIn("approve 02-missing-approval", body)
            self.assertNotRegex(body, r"/(?:Users|home)/")
        html = bodies(message)[1]
        self.assertEqual(html.count("Fixed in "), 19)
        self.assertNotIn("<svg", html)
        self.assertIn('content="light only"', html)
        parser = Balanced()
        parser.feed(html)
        self.assertEqual(parser.open, [])
        attached, = message.iter_attachments()
        self.assertEqual(attached.get_filename(), "report.html")
        self.assertIn("<h1>19 of 19 fixed</h1>", attached.get_content())

    def test_a_run_that_died_is_not_dressed_up(self):
        message = recorded(DIED)
        self.assertEqual(message["Subject"], "Samaritan run died early: 4 cases need you, 12 of 19 bugs fixed")
        for body in bodies(message):
            for text in ("The run died before its planned end", "at least 6h is required", "6 cases never started", "Not fixed",
                         "Wrong amounts, currencies and orders are ignored", "Not finished"):
                self.assertIn(text, body)
            self.assertNotIn("Nothing else went wrong", body)
            self.assertNotIn("The test included these", body)
        html = bodies(message)[1]
        self.assertIn("</span>Stopped</p>", html)
        self.assertIn("12 of 19 fixed</h2>", html)
        self.assertEqual(html.count("background:#ffaba3"), 1)

    def test_text_from_apps_cannot_become_markup(self):
        view = SimpleNamespace(kind="bad", row={"status": "blocked", "reason": "<script>alert(1)</script>"}, said="<b>x</b>",
                               blocker="repair", confirmed={}, after={}, before={}, id="one", position=1)
        with patch.object(digest, "needs", return_value=digest.needs(view, SimpleNamespace(command="queue"))):
            html = bodies(recorded(PASSED))[1]
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_sends_over_checked_tls_and_tries_again(self):
        server = MagicMock()
        server.__enter__.return_value = server
        with (patch.dict(os.environ, MAIL), patch("repair.digest.time.sleep") as sleep,
              patch("repair.digest.smtplib.SMTP_SSL", side_effect=[OSError("offline"), server]) as connect):
            digest.send(recorded(PASSED))
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0, 60])
        context = connect.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertGreaterEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        sent, = server.send_message.call_args.args
        self.assertEqual((sent["To"], sent["From"]), (MAIL["SAMARITAN_EMAIL_TO"], MAIL["SAMARITAN_SMTP_USER"]))

    def test_problems_name_the_setting_but_never_its_value(self):
        with patch.dict(os.environ, {**MAIL, "SAMARITAN_SMTP_PASSWORD": ""}):
            self.assertEqual(digest.mail_problem(), "The email digest needs SAMARITAN_SMTP_PASSWORD.")
        refused = smtplib.SMTPAuthenticationError(535, b"sender@example.com not-a-real-password")
        with patch.dict(os.environ, MAIL), patch("repair.digest.smtplib.SMTP_SSL") as connect:
            connect.return_value.login.side_effect = refused
            problem = digest.mail_problem()
        self.assertIn("SMTPAuthenticationError", problem)
        self.assertNotIn("example.com", problem)
        self.assertNotIn("password", problem)

    def test_a_failed_email_changes_nothing_and_leaks_nothing(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, MAIL), Queue.open(PASSED) as queue:
            output, run = io.StringIO(), Path(directory)
            supervisor = Supervisor(REHEARSAL, run)
            supervisor.details = json.loads((PASSED / "plan.json").read_text())
            with redirect_stdout(output), patch("repair.unattended.send", side_effect=OSError("owner@example.com")):
                supervisor.write_digest(queue)
            saved = (run / "digest.eml").read_bytes()
        self.assertIn('"digest_failed", "reason": "OSError"', output.getvalue())
        for value in MAIL.values():
            self.assertNotIn(value, output.getvalue())
            self.assertNotIn(value.encode(), saved)
        self.assertIsNone(message_from_bytes(saved, policy=policy.default)["To"])

    def test_agents_never_see_the_mail_settings(self):
        with patch.dict(os.environ, MAIL):
            self.assertFalse([name for name in worker_env() if name.startswith("SAMARITAN_")])

    def test_nothing_is_sent_unless_asked(self):
        errors = io.StringIO()
        with (patch.dict(os.environ, dict.fromkeys(MAIL, "")), patch("repair.digest.smtplib.SMTP_SSL") as connect,
              redirect_stderr(errors)):
            self.assertEqual(unattended_main(["--digest", str(PASSED), "--send"]), 2)
        connect.assert_not_called()
        self.assertIn("Not sent. The email digest needs SAMARITAN_EMAIL_TO", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
