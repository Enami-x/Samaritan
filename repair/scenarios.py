"""Synthetic customer cases. Each plants one bug in the healthy app, or none at all.

`failing` is the answer key. It checks that the planted bug behaves as intended and is never shown to an
agent; the investigator gets only the complaint, the app and the checks that were observed to fail.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from verifier.project import LABEL, SPEC, Project
from verifier.proof import CANDIDATE_FILES, CHECK_NAMES, candidate_sources
from verifier.provider import ProofBlocked

from .state import Blocked
from .workers import ROOT


API_DOC = ROOT / "repair/stripe-events.md"
APP = ROOT / "fixtures/order_app.py"
WEBHOOK = ROOT / "fixtures/fixed/webhook.py"
NEUTRAL = ("Order webhook subscription with the correct Stripe event name.", "Order webhook subscription.")
NO_AMOUNT_GUARD = ((" AND amount = ?", ""), ('intent["amount_received"], ', ""))
NO_PENDING_GUARD = ("\n           AND state = 'pending'", "")


@dataclass(frozen=True)
class Scenario:
    complaint: str
    failing: tuple
    app: tuple = ()
    webhook: tuple = ()

    # What a repair needs to know about the integration. `ProjectCase` answers the same for any other API.
    api: ClassVar[str] = "Stripe"
    reference: ClassVar[Path] = API_DOC
    files: ClassVar[tuple] = CANDIDATE_FILES
    checks: ClassVar[tuple] = CHECK_NAMES
    private: ClassVar[frozenset] = frozenset()
    label: ClassVar[str] = "offline-test-double"
    project: ClassVar[None] = None

    def context(self):
        return {}

    def candidate(self, directory):
        return candidate_sources(directory)

    def contract(self):
        return (API_DOC,)

    def sources(self):
        """Return the customer's files. Every edit must match exactly once, or the bug is not planted."""
        files = {}
        for path, edits in ((APP, self.app), (WEBHOOK, (NEUTRAL, *self.webhook))):
            text = path.read_text(encoding="utf-8")
            for old, new in edits:
                if text.count(old) != 1:
                    raise ValueError(f"Scenario edit does not match {path.name} exactly once: {old!r}")
                text = text.replace(old, new)
            files[path.name] = text
        return files


DEFAULT_SCENARIO = "wrong-event-name"
SCENARIOS = {
    "wrong-event-name": Scenario(
        "A successful payment leaves the order unpaid.", ("app.success",),
        webhook=(("payment_intent.succeeded", "payment_intent.success"),)),
    "dollars-for-cents": Scenario(
        "Stripe shows the full amount was paid, but no order is ever marked paid.", ("app.success",),
        app=(('intent["amount_received"]', 'intent["amount_received"] / 100'),)),
    "wrong-metadata-key": Scenario(
        "Payments succeed in Stripe and our webhook returns no error, but orders stay pending.",
        ("app.success",),
        app=(('intent["metadata"]["order_id"]', 'intent["metadata"].get("orderId")'),)),
    "double-fulfillment": Scenario(
        "Some customers are sent the same order twice after paying once.", ("app.duplicate",),
        app=(NO_PENDING_GUARD, ("order_id TEXT PRIMARY KEY REFERENCES", "order_id TEXT NOT NULL REFERENCES"))),
    "fulfills-declined": Scenario(
        "We shipped orders whose card payments were declined.",
        ("app.decline", "app.rejects_invalid_events"),
        app=((' or intent["status"] != "succeeded"', ""), *NO_AMOUNT_GUARD),
        webhook=(('event["type"] == "payment_intent.succeeded"', 'event["type"].startswith("payment_intent.")'),)),
    "accepts-wrong-amount": Scenario(
        "An order was fulfilled although the customer paid less than the order total.",
        ("app.rejects_invalid_events",), app=NO_AMOUNT_GUARD),
    "accepts-wrong-currency": Scenario(
        "An order priced in USD was marked paid by a payment in another currency.",
        ("app.rejects_invalid_events",),
        app=((" AND currency = ?", ""), (', intent["currency"]', ""))),
    "crash-on-payment": Scenario(
        "Our webhook returns an error for every successful payment.",
        ("app.success", "app.duplicate", "app.rejects_invalid_events"),
        app=(('intent["amount_received"]', 'intent["amount"]'),)),
    "crash-on-redelivery": Scenario(
        "Stripe keeps retrying some webhooks because our endpoint errors on them, although those orders are paid.",
        ("app.duplicate",), app=(NO_PENDING_GUARD,)),
    "healthy-app": Scenario("A customer says their payment did not go through.", ()),
}


class ProjectCase:
    """A customer's own project folder. Its checks take the place of a planted bug's answer key."""

    failing, label = None, LABEL

    def __init__(self, directory):
        self.project = Project(directory)
        self.api, self.complaint, self.reference = self.project.api, self.project.complaint, self.project.reference
        self.files, self.checks, self.private = self.project.files, self.project.names, self.project.private

    def context(self):
        """The rest of the app, for the repair worker to read. Changes to these files are not kept."""
        app = self.project.app
        names = {path.relative_to(app).as_posix(): path for path in self.project.everything() if app in path.parents}
        return {name: path.read_bytes() for name, path in names.items() if name not in self.files}

    def candidate(self, directory):
        return self.project.sources(directory)

    def contract(self):
        return tuple(self.project.everything())

    def sources(self):
        try:
            return {name: path.read_text(encoding="utf-8")
                    for name, path in zip(self.files, self.project.sources(self.project.app))}
        except UnicodeDecodeError:
            raise ProofBlocked("The files to repair must be UTF-8 text.") from None


def project_name(directory):
    """Name a project by its path, relative to this checkout if it is inside, so evidence reads the same anywhere."""
    path = Path(directory).resolve()
    return path.relative_to(ROOT).as_posix() if ROOT in path.parents else str(path)


def check_scenario(name):
    """Refuse a scenario that does not exist, or a project folder that is not usable, before it is queued."""
    if name in SCENARIOS:
        return
    if not (ROOT / name / SPEC).is_file():
        raise Blocked(f"Unknown scenario {name}. Give a folder with a {SPEC}, or one of: {', '.join(SCENARIOS)}.")
    try:
        ProjectCase(ROOT / name)
    except ProofBlocked as exc:
        raise Blocked(str(exc)) from None


def open_scenario(name, case_directory, *, new):
    """A project is copied into the case when it starts, so later edits to the original cannot change the case."""
    if name in SCENARIOS:
        return SCENARIOS[name]
    copy = case_directory / "project"
    if new:
        check_scenario(name)
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(ROOT / name, copy, ignore=shutil.ignore_patterns("__pycache__"))
    return ProjectCase(copy)
