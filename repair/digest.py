"""Put an unattended run in one email: first what needs a person and what went wrong, then what was fixed."""

import os
import smtplib
import ssl
import time
from collections import Counter
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from .page import CHECKS, PAGE_FILE, CaseView, clean, day, length, limits, load, render_page, several, short, went_wrong
from .queue import QUEUE_DB, Queue
from .report import _seconds, judge_run


DIGEST_FILE = "digest.eml"
SETTINGS = ("SAMARITAN_EMAIL_TO", "SAMARITAN_SMTP_USER", "SAMARITAN_SMTP_PASSWORD")
SMTP_HOST = "smtp.gmail.com"  # unless SAMARITAN_SMTP_HOST names another server that speaks TLS on this port
SMTP_PORT = 465
SEND_AFTER = (0, 60, 300)  # seconds to wait before each attempt
ON_PURPOSE = "The test did this on purpose."
FONT = "font-family:'Helvetica Neue','Segoe UI',Arial,sans-serif"


def listed(items):
    items = [str(item) for item in items]
    return " and ".join([", ".join(items[:-1]), items[-1]] if len(items) > 1 else items)


def mark(kind, back, front, size=18):
    """The round tick or cross of the report, drawn with a character because mail apps drop SVG."""
    return (f'<span style="display:inline-block;width:{size}px;height:{size}px;margin-right:{size // 3}px;border-radius:50%;'
            f'background:{back};color:{front};font-size:{size * 2 // 3}px;line-height:{size}px;font-weight:bold;text-align:center;'
            f'vertical-align:{round(size / 9)}px">{"&#10003;" if kind == "good" else "&#10005;"}</span>')


def needs(view, queue):
    """What a person has to do about one case, as (what happened, what to do, commands), or nothing if it is fixed."""
    status = view.row["status"] if view.row else "not added"
    if view.kind == "good" or status == "not added":
        return None
    said = f"The customer said: \u201c{view.said}\u201d "
    # The verifier stops at the first set of checks that fails, so the last set with a failure is the one that decided.
    failed = next((names for checks in (view.confirmed, view.after, view.before) for names in
                   [[CHECKS.get(name, name.replace("_", " ")) for name, check in checks.items() if not check["passed"]]]
                   if names), [])
    if view.blocker == "approval":
        return ("Waiting for the customer\u2019s approval", "Samaritan has not touched this app. Ask the customer. If they "
                "agree, run:", (f"{queue.command} approve {view.id}", f"{queue.command} work --drain"))
    if view.blocker == "not_reproduced":
        return ("Could not find a problem", f"{said}All {len(view.before)} checks passed, so nothing was changed. Ask them "
                "for an example, such as an order and the time it happened.", ())
    if status == "failed":
        return ("Not fixed", f"{said}The verifier rejected the last fix. Still failing: {'; '.join(failed) or 'see the report'}.", ())
    if status == "blocked":
        return "Stuck", f"{said}{view.row['reason']}", (f"{queue.command} retry {view.id}",)
    return ("Not finished", f"{said}The run ended before this case did.", (f"{queue.command} work --drain",))


def earlier_run(directory, plan):
    """The run of the same plan before this one, if it did not pass."""
    before = [path for path in directory.parent.glob(f"*-{directory.name.split('-', 1)[-1]}") if path.name < directory.name
              and not path.is_symlink() and (path / QUEUE_DB).is_file() and load(path / "plan.json")]
    if not before:
        return None
    details = load(max(before) / "plan.json")
    with Queue.open(max(before)) as queue:
        run = judge_run(queue, details, running=False)
    if run.passed:
        return None
    solved = sum(status == "solved" for status in run.actual.values())
    planned = sum(case["expected"] == "solved" for case in details["cases"].values())
    how = "died" if run.died else "ended"
    return (f"The run before this one did not pass. It {how} after {length(_seconds(run.end, run.start))} with {solved} of "
            f"{planned} bugs fixed.")


def went_badly(run, views, directory, plan):
    """Everything that did not go smoothly, whether the test caused it or not."""
    number = {view.id: view.position for view in views}
    if run.died:
        yield "The run died before its planned end and recorded nothing more."
    elif run.finished and run.finished["early"]:
        yield "The run was stopped before its planned end."
    for text, result in run.criteria:
        if result == "NOT MET":
            yield f"Requirement not met. {short(text)}."
    missing = sum(view.row is None for view in views)
    if missing:
        yield f"{several(missing, 'case')} never started."
    if run.killed:
        after = (f"The next worker took over {length(_seconds(run.resumed['at'], run.killed['at']))} later and kept the "
                 "steps that were already done." if run.resumed else "The case was not picked up again.")
        yield (f"The worker was killed {length(_seconds(run.killed['at'], run.start))} in, during case "
               f"{number[run.killed['target']]}. {after} {ON_PURPOSE}")
    retries = [item for item in run.events if item["event"] == "retry_scheduled"]
    hit = [item for item in retries if run.down and item["at"] >= run.down["at"] and (not run.up or item["at"] <= run.up["at"])]
    if run.down:
        lasted = f"for {length(_seconds(run.up['at'], run.down['at']))}" if run.up else "and did not come back"
        cases = Counter(number[item["case"]] for item in hit)
        tried = (f" Case{'s' * (len(cases) != 1)} {listed(sorted(cases))} failed {several(len(hit), 'time')} in that time and "
                 "retried without help." if hit else "")
        yield f"Omega was unavailable {lasted}, {length(_seconds(run.down['at'], run.start))} in.{tried} {ON_PURPOSE}"
    for item in retries:
        if item not in hit:
            yield f"Case {number[item['case']]} failed and was retried: {item.get('reason', 'no reason recorded')}"
    if run.rejected:
        yield f"The verifier rejected {run.rejected} fix{'es' * (run.rejected != 1)}, and Tirion had to redo the work."
    if run.unplanned > 0:
        yield f"The worker restarted {several(run.unplanned, 'time')} that nobody planned."
    if run.humans:
        yield f"A person stepped in {several(run.humans, 'time')}."
    before = earlier_run(directory, plan)
    if before:
        yield before


class Digest:
    """The email about one run. `html` looks like the report page; `text` is for mail apps that show no HTML."""

    def __init__(self, queue, plan, *, running=False):
        run = judge_run(queue, plan, running=running)
        views = [CaseView(run, plan, queue, number, case_id) for number, case_id in enumerate(plan["cases"], 1)]
        repairs = [view for view in views if view.case["expected"] == "solved"]
        fixed = [view for view in repairs if view.kind == "good"]
        self.needs = [(view.position, *todo) for view in views for todo in [needs(view, queue)] if todo]
        self.broken = {view.position for view in views if view.kind == "bad"}
        self.all_planned = not run.wrong and all(view.kind == "held" for view in views if needs(view, queue))
        self.badly = list(went_badly(run, views, queue.evidence, plan))
        self.fixed = [(view.position, view.said, " ".join(went_wrong(name, check) for name, check in view.before.items()
                                                       if not check["passed"]), view.took, [few for few, _ in view.notes()])
                      for view in fixed]
        self.limits = list(limits(run, plan, views))
        self.good, self.state = run.state == "PASSED", run.state.capitalize()
        self.score = f"{len(fixed)} of {len(repairs)} fixed"
        score = self.score.replace("fixed", "bugs fixed")
        verdict = {"PASSED": "passed", "FAILED": "failed", "STOPPED": "died early"}.get(run.state, "still going")
        count = len(self.needs)
        self.title = f"{several(count, 'case')} need{'s' * (count == 1)} you" if count else "Nothing needs you"
        self.subject = f"Samaritan run {verdict}: {self.title[:1].lower() + self.title[1:]}, {score}"
        people = "nobody helping" if not run.humans else f"{several(run.humans, 'human action')}"
        self.verdict = f"The run {verdict}. {score} in {length(_seconds(run.end, run.start))}, with {people}."
        self.when = f"Unattended run, {day(run.start)} to {datetime.fromisoformat(run.end):%H:%M} UTC"
        self.calm = "" if run.rejected or run.unplanned > 0 or not self.good else (
            f"Nothing else went wrong: no fix was rejected, and the worker was never silent for more than {length(run.gap)}.")

    def text(self):
        lines = ["SAMARITAN", self.when, "", self.title.upper(), self.verdict, ""]
        if self.needs:
            lines += ["NEEDS YOU"] + ([PLANNED] if self.all_planned else []) + [""]
            for number, what, todo, commands in self.needs:
                lines += [f"Case {number}: {what}", todo, *(f"    {command}" for command in commands), ""]
        lines += ["WHAT WENT WRONG", *(f"- {item}" for item in self.badly or ["Nothing."]), *([self.calm] if self.calm else []), ""]
        lines += [self.score.upper(), *(f"{number}. {said}\n   Found: {found} Fixed in {took}."
                                        for number, said, found, took, _ in self.fixed), ""]
        lines += ["WHAT THIS RUN DOES NOT SHOW", *(f"- {item}" for item in self.limits), "", ATTACHED]
        return "\n".join(lines) + "\n"

    def html(self):
        """Mail apps ignore most of CSS, so the boxes are table cells and the marks are characters."""
        def big(tag, text, above):
            return (f'<{tag} class="big" style="margin:{above}px 0 0 -3px;font-size:76px;line-height:.92;font-weight:800;'
                    f'letter-spacing:-.06em">{text}</{tag}>')

        def heading(text):
            return f'<h2 style="margin:56px 0 10px;font-size:26px;line-height:1.2;letter-spacing:-.02em">{text}</h2>'

        def table(rows):
            return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{"".join(rows)}</table>'

        def listing(items):
            return table(f'<tr><td style="padding:11px 0;border-bottom:1px solid #d8ddd6">{clean(item)}</td></tr>' for item in items)

        def todo(number, what, text, commands):
            broken = number in self.broken
            look = "background:#ffaba3;color:#3d0804;border:2px solid #ffaba3" if broken else "border:2px solid #6d7b6b"
            code = "".join(f'<div style="margin-top:8px;padding:9px 11px;background:#f2f4f1;color:#10240f;border-radius:3px;'
                           f'font:13px/1.5 Menlo,Consolas,monospace;word-break:break-word">{clean(command)}</div>'
                           for command in commands)
            return (f'<tr><td style="padding:14px;border-radius:3px;{look}"><b style="font-size:14px">{number}</b><br><b style="'
                    f'font-size:19px;line-height:1.3">{clean(what)}</b><div style="margin-top:6px">{clean(text)}</div>{code}</td>'
                    '</tr><tr><td height="6" style="font-size:0;line-height:0">&nbsp;</td></tr>')

        def box(number, said, _, took, notes):
            """One green cell. The table in it fills the cell, so the status sits at the bottom where that is supported."""
            noted = "".join(f'<div style="margin-top:6px;font-size:14px">{clean(note)}</div>' for note in notes)
            status = f"{mark('good', '#06280f', '#7fe093')}Fixed in {took}"
            return ('<td width="50%" height="1" style="height:1px;padding:13px;border-radius:3px;background:#7fe093;color:#06280f;'
                    'vertical-align:top"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="height:100%;'
                    f'color:#06280f"><tr><td style="vertical-align:top"><b style="font-size:14px">{number}</b><div style="margin-top:'
                    f'4px;font-size:17px;line-height:1.28;font-weight:600">{clean(said)}</div>{noted}</td></tr><tr><td style="'
                    f'padding-top:14px;vertical-align:bottom"><b>{status}</b></td></tr></table></td>')

        def wall():
            for left in range(0, len(self.fixed), 2):
                pair = [box(*item) for item in self.fixed[left:left + 2]] + ['<td width="50%"></td>']
                yield (f'<tr>{pair[0]}<td><div style="width:6px"></div></td>{pair[1]}</tr><tr><td colspan="3" height="6" '
                       'style="font-size:0;line-height:0">&nbsp;</td></tr>')

        parts = [table([f'<tr><td style="font-size:14px;vertical-align:top"><b>Samaritan</b></td><td align="right" style="padding-left:28px;font-size:14px;color:'
                        f'#51624f">{self.when}</td></tr>']),
                 f'<p style="margin:40px 0 0;font-size:26px;line-height:1.2;font-weight:700;letter-spacing:-.02em">'
                 f'{mark(*(("good", "#138a36") if self.good else ("bad", "#c9352b")), "#ffffff", 26)}{self.state}</p>',
                 big("h1", self.title, 12),
                 f'<p style="margin:22px 0 0;font-size:20px;line-height:1.42">{self.verdict.split(". ", 1)[1] if self.good else self.verdict}</p>']
        if self.needs:
            parts += [heading("Needs you"), f'<p style="margin:0 0 14px">{PLANNED}</p>' if self.all_planned else "",
                      table(todo(*item) for item in self.needs)]
        parts += [heading("What went wrong"), listing(self.badly or ["Nothing went wrong."]),
                  f'<p style="margin:12px 0 0">{self.calm}</p>' if self.calm else "",
                  big("h2", self.score, 64), '<div style="height:20px"></div>', table(wall()),
                  heading("What this run does not show"), listing(self.limits),
                  f'<p style="margin:28px 0 0;color:#51624f">{ATTACHED}</p>']
        return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                '<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light only">'
                f'<title>{self.subject}</title><style>:root {{ color-scheme: light only; }} @media (max-width: 600px) '
                '{ .big { font-size: 45px !important; } }</style></head><body style="margin:0;background:#ffffff"><div style="'
                f'max-width:640px;margin:0 auto;padding:28px 18px 56px;background:#ffffff;color:#10240f;font-size:16px;'
                f'line-height:1.5;{FONT}">{"".join(parts)}</div></body></html>')


PLANNED = "The test included these to see whether Samaritan knows when to stop and ask."
ATTACHED = f"The full report is attached as {PAGE_FILE}. Open it in a browser to see each case, its fix and its checks."


def compose(queue, plan, *, running=False):
    """The email without any addresses, so that a saved copy can be shared."""
    digest, message = Digest(queue, plan, running=running), EmailMessage()
    message["Subject"], message["Date"] = digest.subject, formatdate(localtime=True)
    message["Message-ID"], message["X-Unsent"] = make_msgid(domain="samaritan.invalid"), "1"  # opens as a draft in Outlook
    message.set_content(digest.text())
    message.add_alternative(digest.html(), subtype="html")
    message.add_attachment(render_page(queue, plan, running=running), subtype="html", filename=PAGE_FILE)
    return message


def wanted():
    return bool(os.environ.get(SETTINGS[0]))


def missing_settings():
    return [name for name in SETTINGS if not os.environ.get(name)]


def connect():
    """Sign in to the mail server, but only over modern TLS and only if its certificate proves who it is."""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    server = smtplib.SMTP_SSL(os.environ.get("SAMARITAN_SMTP_HOST") or SMTP_HOST, SMTP_PORT, timeout=30, context=context)
    try:
        server.login(os.environ[SETTINGS[1]], os.environ[SETTINGS[2]])
    except BaseException:
        server.close()
        raise
    return server


def mail_problem():
    """Find out before the run, not after it, that the email could not be sent. Never repeats an address or a password."""
    if missing_settings():
        return f"The email digest needs {listed(missing_settings())}."
    try:
        with connect():
            return None
    except (OSError, UnicodeError) as exc:
        return f"The mail server did not let Samaritan sign in ({exc.__class__.__name__})."


def send(message, *, waits=SEND_AFTER):
    """Send the digest, and try again if the connection is down."""
    del message["X-Unsent"]
    message["From"], message["To"] = os.environ[SETTINGS[1]], os.environ[SETTINGS[0]]
    for attempt, seconds in enumerate(waits, 1):
        time.sleep(seconds)
        try:
            with connect() as server:
                server.send_message(message)
            return
        except OSError:
            if attempt == len(waits):
                raise
