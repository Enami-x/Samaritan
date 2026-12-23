import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repair.page import CHECKS, clean, diff, inline, prose, render_page, short, went_wrong
from repair.queue import Queue
from repair.state import timestamp
from repair.unattended import REHEARSAL, main as unattended_main


RUNS = Path(__file__).resolve().parents[1] / "evidence/unattended"
PASSED, DIED = RUNS / "20261223T050735Z-full-stripe", RUNS / "20261222T192023Z-full-stripe"
VOID = {"meta", "br", "hr", "img", "input", "link"}


class Balanced(HTMLParser):
    """Fails on tags that are not closed in order, which is what unescaped text from an app would cause."""

    def __init__(self):
        super().__init__()
        self.open, self.count = [], 0

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if tag not in VOID:
            self.open.append(tag)

    def handle_endtag(self, tag):
        if self.open.pop() != tag:
            raise AssertionError(f"</{tag}> closes something else on line {self.getpos()[0]}")


def recorded(directory):
    with Queue.open(directory) as queue:
        return render_page(queue, json.loads((directory / "plan.json").read_text()), running=False)


class PageTests(unittest.TestCase):
    def assert_sound(self, page):
        parser = Balanced()
        parser.feed(page)
        self.assertEqual(parser.open, [])
        self.assertGreater(parser.count, 100)
        self.assertNotRegex(page, r"(?:src|href)=.https?:|@import|url\(")
        self.assertNotRegex(page, r"/(?:Users|home)/")
        self.assertIn("color-scheme: only light", page)
        self.assertNotIn("prefers-color-scheme", page)

    def test_the_six_hour_run_is_shown_as_it_was_judged(self):
        page = recorded(PASSED)
        self.assert_sound(page)
        for text in ("</svg>Passed</p>", "<h1>19 of 19 fixed</h1>", "ran for 6h 30m with no human help",
                     "repaired 19 broken Stripe integrations", "a killed worker and an Omega outage",
                     "Worker killed, back in 5s", "Omega down for 10m", "It retried 4 times by itself",
                     "9 different ones", "real payments in Stripe&#x27;s test mode, not with live ones"):
            self.assertIn(text, page)
        self.assertEqual(page.count('<a class="box '), 22)
        self.assertEqual(page.count("<dialog "), 22)
        self.assertEqual(page.count('class="mark good" href'), 19)
        self.assertEqual(page.count("<h3>What Tirion changed</h3>"), 19)
        self.assertNotIn("NOT MET".capitalize(), page)

    def test_a_run_that_died_does_not_look_like_a_pass(self):
        page = recorded(DIED)
        self.assert_sound(page)
        self.assertIn("</svg>Stopped</p>", page)
        self.assertNotIn("</svg>Passed</p>", page)
        self.assertIn("<h1>12 of 19 fixed</h1>", page)
        self.assertIn("No. The verifier did not accept the result.", page)
        self.assertIn("The run died before its planned end", page)
        self.assertIn('<svg class="icon bad"', page)
        self.assertIn("Not met", page)

    def test_a_run_that_has_just_started_can_be_shown(self):
        with TemporaryDirectory() as directory, Queue.open(Path(directory)) as queue:
            plan = {"name": "x", "provider": "offline", "started_at": timestamp(), "minutes": 1, "required_minutes": 1,
                    "minute_seconds": 60, "max_heartbeat_gap_seconds": 300, "kill": "x", "cases": REHEARSAL.cases()}
            queue.enqueue(next(iter(plan["cases"])))
            page = render_page(queue, plan)
        self.assert_sound(page)
        self.assertIn("</svg>Running</p>", page)
        self.assertIn("Not added yet", page)

    def test_a_failure_is_only_described_as_it_was_recorded(self):
        def seen(name, **observed):
            return went_wrong(name, {"passed": False, "observed": observed})
        unpaid, paid = ["pi", 1250, "usd", "pending"], ["pi", 1250, "usd", "paid"]
        self.assertIn("nothing was shipped", seen("app.success", order=unpaid))
        self.assertIn("the app crashed", seen("app.success", order=unpaid, app_error="KeyError"))
        self.assertIn("shipped the order twice", seen("app.duplicate", order=paid, fulfillment_count=2))
        self.assertIn("crashed on it", seen("app.duplicate", order=paid, fulfillment_count=1, app_error="IntegrityError"))
        self.assertIn("shipped it", seen("app.decline", order=paid))
        self.assertEqual(seen("app.rejects_invalid_events", cases={"amount_short": "accepted", "unknown_order": "ignored"}),
                         "The app shipped orders for payments it should refuse: too little money.")
        for name in ("app.success", "app.duplicate", "app.decline", "app.rejects_invalid_events"):
            self.assertEqual(seen(name), CHECKS[name] + ".")
        self.assertEqual(seen("sends_a_refused alert again"), "Sends a refused alert again.")

    def test_text_from_apps_and_agents_cannot_become_markup(self):
        attack = "<script>alert(1)</script>"
        for shown in (clean(attack), inline(f"`{attack}` {attack}"), prose(f"{attack} `{attack}` **{attack}**\n- {attack}\n```js\n{attack}\n```"),
                      diff(f"--- a/x\n+++ b/{attack}\n@@ -1 +1 @@\n-{attack}\n+{attack}")):
            self.assertNotIn("<script", shown)
            self.assertIn("&lt;script&gt;", shown)

    def test_times_are_short_and_home_folders_are_left_out(self):
        self.assertEqual([short(text) for text in ("0m 05s", "10m 00s", "6h 30m", "2h 00m", "1m 21s", "0m 00s")],
                         ["5s", "10m", "6h 30m", "2h", "1m 21s", "0s"])
        self.assertEqual(clean("open '/Users/someone/x/y'"), "open &#x27;~/x/y&#x27;")

    def test_the_command_refuses_a_folder_that_is_not_a_run(self):
        with TemporaryDirectory() as directory, patch("sys.stderr"):
            self.assertEqual(unattended_main(["--page", directory]), 2)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
