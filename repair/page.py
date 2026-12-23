"""Show a recorded unattended run as one HTML page that opens in any browser and loads nothing else."""

import json
import re
from datetime import datetime
from html import escape
from pathlib import Path
from string import Template

from verifier.project import SPEC

from .report import _length, _seconds, judge_run, rejected_fixes
from .scenarios import SCENARIOS


TEMPLATE = Path(__file__).with_name("page.html")
PAGE_FILE = "report.html"
PLOT_WIDTH = 900  # the width in pixels at which marks must not overlap; the plot itself stretches
MARK = 12
ROW = 18
TICKS = (1, 5, 10, 30, 60, 300, 600, 1800, 3600, 7200, 14400)
STAGES = {"baseline": "Reproduced", "investigation": "Investigated by Omega", "patch": "Fixed by Tirion",
          "verification": "Proved offline", "sandbox": "Confirmed with Stripe"}
CHECKS = {
    "app.every_delivery": "Handles every event without crashing",
    "app.pending_before_delivery": "Orders wait for payment",
    "app.success": "A successful payment marks the order paid and ships it once",
    "app.duplicate": "The same event sent twice ships nothing extra",
    "app.decline": "A declined payment ships nothing",
    "app.rejects_invalid_events": "Wrong amounts, currencies and orders are ignored",
    "provider.success": "Stripe shows the payment was captured",
    "provider.decline": "Stripe shows the card was declined",
}
REFUSED = {"amount_short": "too little money", "amount_excess": "too much money", "currency_mismatch": "the wrong currency",
           "intent_mismatch": "a different payment", "unknown_order": "an order that does not exist",
           "livemode_event": "a payment from the wrong Stripe mode",
           "payment_not_succeeded": "a payment that had not gone through"}
VERDICTS = {"PASSED": "good", "FAILED": "bad", "STOPPED": "bad", "RUNNING": "busy"}
BLOCKED = {"approval": "Waited for approval", "not_reproduced": "Nothing to fix"}


def icon(name):
    return f'<svg class="icon {name}" aria-hidden="true"><use href="#{name}"/></svg>'


def short(text):
    """Times as people say them: 5s instead of 0m 05s, and 10m instead of 10m 00s."""
    return re.sub(r"\b(\d+[hm]) 00[ms]\b", r"\1", re.sub(r"\b0m 0?(\d+s)\b", r"\1", text))


def length(seconds):
    return short(_length(seconds))


def clean(text):
    """Escape recorded text, and leave out whose computer it came from."""
    return escape(re.sub(r"/(?:Users|home)/[^/\s]+/", "~/", str(text)))


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def checks_in(path):
    """The checks of a saved report as {name: check}, or nothing if it is missing or damaged."""
    try:
        result, = load(path)["results"]
        return {check["check"]: check for check in result["checks"]}
    except (TypeError, KeyError, ValueError):
        return {}


def inline(text):
    shown = re.sub(r"`([^`]+)`", r"<code>\1</code>", clean(text))
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", shown)


def prose(text):
    """The little Markdown that agents write: paragraphs, lists, code and bold."""
    parts = []
    for number, block in enumerate(text.split("```")):
        if number % 2:
            _, _, code = block.partition("\n")
            parts.append(f"<pre><code>{clean(code.rstrip())}</code></pre>")
            continue
        items = []
        for line in [*block.splitlines(), ""]:
            line = line.strip()
            shown = inline(line.lstrip("#").strip())
            if line.startswith(("- ", "* ")):
                items.append(f"<li>{shown[2:]}</li>")
                continue
            if items:
                parts.append(f"<ul>{''.join(items)}</ul>")
                items = []
            if line:
                parts.append(f"<p>{shown}</p>")
    return "".join(parts)


def diff(text):
    lines = []
    for line in text.splitlines():
        if line.startswith("--- "):
            continue
        kind = ("file" if line.startswith("+++ ") else "at" if line.startswith("@@") else
                "add" if line.startswith("+") else "cut" if line.startswith("-") else "")
        shown = line[len("+++ b/"):] if kind == "file" else line
        lines.append(f'<span class="{kind}">{clean(shown) or " "}</span>')
    return f"<pre>{''.join(lines)}</pre>"


def stages(directory):
    """How long each finished stage took, not counting time spent waiting for a retry."""
    took, since = {}, None
    for line in read(directory / "restart.jsonl").splitlines():
        try:
            entry = json.loads(line)
            if entry["event"] == "checkpoint_saved" and since:
                took[entry["stage"]] = _seconds(entry["at"], since)
            if entry["event"] in ("started", "resumed", "checkpoint_saved"):
                since = entry["at"]
        except (ValueError, KeyError, TypeError):
            continue
    return took


def sentence(name):
    return name[:1].upper() + name[1:].replace("_", " ") + "."


def went_wrong(name, check):
    """What a failed check saw, in plain words. Says only what was recorded."""
    seen = check.get("observed") if isinstance(check.get("observed"), dict) else {}
    crashed, order = "app_error" in seen, seen.get("order")
    state = order[3] if isinstance(order, list) and len(order) > 3 else ""
    if name == "app.success" and state == "pending":
        return ("A customer paid and the app crashed, so the order stayed unpaid." if crashed else
                "A customer paid, but the order stayed unpaid and nothing was shipped.")
    if name == "app.duplicate" and crashed:
        return "Stripe sent the same payment message again, and the app crashed on it."
    if name == "app.duplicate" and seen.get("fulfillment_count", 0) > 1:
        return "Stripe sent the same payment message twice, and the app shipped the order twice."
    if name == "app.decline" and state == "paid":
        return "A card was declined, but the app marked the order as paid and shipped it."
    if name == "app.rejects_invalid_events" and isinstance(seen.get("cases"), dict):
        taken = [words for case, words in REFUSED.items() if seen["cases"].get(case) == "accepted"]
        if taken:
            return f"The app shipped orders for payments it should refuse: {', '.join(taken)}."
        if "crashed" in seen["cases"].values():
            return "The app crashed on wrong payments instead of refusing them."
    return sentence(CHECKS.get(name, name))


def cause(brief):
    """The first paragraph of Omega's notes, which names the cause."""
    first = brief.strip().split("\n\n")[0].replace("**Likely cause:**", "").replace("Likely cause:", "").strip()
    return first[:1].upper() + first[1:] if not first.startswith("`") else first


def several(count, word):
    return f"{count} {word}{'s' * (count != 1)}"


class CaseView:
    """What the page says about one case: a box on the wall, and the story that opens from it."""

    def __init__(self, run, plan, queue, number, case_id):
        self.run, self.id, self.position, self.anchor = run, case_id, number, f"case-{number}"
        self.case, self.row, self.total = plan["cases"][case_id], run.rows.get(case_id), len(plan["cases"])
        self.directory = queue.evidence / case_id
        spec = load(self.directory / "project" / SPEC) if self.case.get("project") else None
        api = spec.get("api", "") if spec else "" if self.case.get("project") else "Stripe"
        self.api = re.split(r" (?:REST |Web )?API", api)[0]
        scenario = SCENARIOS.get(self.case["scenario"])
        complaint = spec.get("complaint", "") if spec else scenario.complaint if scenario else ""
        actual, self.settled = run.actual[case_id], case_id in run.settled
        self.blocker = self.row["blocker"] if self.row else None
        if case_id in run.wrong:
            self.kind, self.outcome = "bad", {"solved": "Unexpectedly fixed", "failed": "Not fixed"}.get(actual, "Stuck")
        elif actual == "solved":
            self.kind, self.outcome = "good", "Fixed"
        elif self.settled:
            self.kind, self.outcome = "held", BLOCKED.get(self.blocker, "Held back")
        else:
            self.kind, self.outcome = "busy", {"running": "In progress", "queued": "Waiting"}.get(actual, "Not added yet")
        self.took = length(_seconds(self.row["updated_at"], self.row["enqueued_at"])) if self.settled else ""
        self.before = checks_in(self.directory / "baseline.json")
        self.after = checks_in(self.directory / "patched.json")
        self.confirmed = checks_in(self.directory / "sandbox.json")
        self.said = (complaint if self.before else "The customer has not approved this work yet."
                     if self.blocker == "approval" else complaint or "Not started yet.")

    def notes(self):
        """What the test did to this case, as (a few words for the box, the whole story)."""
        run, notes = self.run, []
        if run.resumed and run.resumed["case"] == self.id:
            back = length(_seconds(run.resumed["at"], run.killed["at"]))
            notes.append(("Survived a crash", "The test killed the worker in the middle of this repair. The next worker "
                          f"took over {back} later and kept the steps that were already done."))
        retries = [item for item in run.events if item["event"] == "retry_scheduled" and item["case"] == self.id]
        if retries:
            times = "once" if len(retries) == 1 else f"{len(retries)} times"
            planned = run.down and all(item["at"] >= run.down["at"] and (not run.up or item["at"] <= run.up["at"])
                                       for item in retries)
            notes.append(("Waited out an outage", f"The test made Omega unavailable during this case. It retried {times} by "
                          "itself until Omega was back.") if planned else
                         ("Retried by itself", f"This case retried {times} by itself. Last reason: "
                          f"{retries[-1].get('reason', '')}"))
        return notes

    def box(self):
        status = f"{self.outcome} in {self.took}" if self.kind == "good" else self.outcome
        notes = "".join(f'<span class="note">{few}</span>' for few, _ in self.notes())
        return (f'<a class="box {self.kind}" href="#{self.anchor}" style="--n:{self.position}"><span class="number">'
                f'{self.position}</span><strong>{clean(self.said)}</strong>{notes}'
                f'<span class="status">{icon(self.kind)}{status}</span></a>')

    def results(self):
        """One row of ticks and crosses for each time the checks were run."""
        rows = [("Before the fix", self.before), ("After the fix", self.after),
                ("Again, with payments in Stripe's test mode", self.confirmed)]
        shown = []
        for label, checks in rows:
            if checks:
                ok = [check["passed"] for check in checks.values()]
                shown.append(f'<tr><th>{label}</th><td class="ticks">{"".join(icon("good" if each else "bad") for each in ok)}'
                             f"</td><td>{sum(ok)} of {len(ok)} passed</td></tr>")
        return f'<table class="results">{"".join(shown)}</table>'

    def story(self):
        failed = {name: check for name, check in self.before.items() if not check["passed"]}
        brief, patch = read(self.directory / "repair-brief.md"), read(self.directory / "patch.diff")
        parts = [f'<p class="event">{clean(text)}</p>' for _, text in self.notes()]
        if failed:
            wrong = "".join(f"<li>{clean(went_wrong(name, check))}</li>" for name, check in failed.items())
            saw = ("The app should do this, but did not:" if self.case.get("project") else
                   "Samaritan tried the app and saw this happen:")
            parts.append(f"<h3>What was wrong</h3><p>{saw}</p><ul>{wrong}</ul>")
        if brief:
            parts.append(f'<p class="cause"><b>Why, according to Omega:</b> {inline(cause(brief))}</p>')
        if patch:
            lines = [line for line in patch.splitlines() if not line.startswith(("+++ ", "--- "))]
            files = [line[len("+++ b/"):] for line in patch.splitlines() if line.startswith("+++ ")]
            cut, add = sum(line.startswith("-") for line in lines), sum(line.startswith("+") for line in lines)
            did = (f"It removed {several(cut, 'line')} and added {add}" if cut and add else
                   f"It added {several(add, 'line')}" if add else f"It removed {several(cut, 'line')}")
            parts.append(f"<h3>What Tirion changed</h3><p>{did} in "
                         f"{clean(' and '.join(files))}. Red is the old code, green is the new code.</p>{diff(patch)}")
        if self.kind == "held":
            did = {"not_reproduced": f"It ran {several(len(self.before), 'check')} on the app and all of them passed. Nothing "
                                     "was broken, so it changed nothing.",
                   "approval": "The customer has to agree before anyone works on their app. Nobody had, so Samaritan did not "
                               "touch it and moved on to the next case."}.get(self.blocker, self.row["reason"] or "")
            parts.append(f"<h3>What Samaritan did</h3><p>{clean(did)}</p><p>That is the right answer here. The test included "
                         "this case to see whether Samaritan knows when not to act.</p>")
        elif self.before and (self.after or self.kind == "bad"):
            answer = {"good": f"Yes. A separate verifier, not the agents, ran the same {several(len(self.before), 'check')} "
                              "before and after the fix.",
                      "bad": "No. The verifier did not accept the result."}.get(self.kind, "Not finished yet.")
            parts.append(f"<h3>Is it really fixed?</h3><p>{answer}</p>{self.results()}")
        return "".join(parts) or f"<p>{self.outcome}.</p>"

    def details(self):
        parts, took = [], stages(self.directory)
        if len(took) > 1:
            steps = "".join(f"<li><span>{label}</span><b>{length(took[name])}</b></li>"
                            for name, label in STAGES.items() if name in took)
            parts.append(f'<h4>How long each step took</h4><ol class="steps">{steps}</ol>')
        if self.before:
            rows = []
            columns = [checks for checks in (self.before, self.after, self.confirmed) if checks]
            for name, check in self.before.items():
                cells = "".join(f"<td>{icon('good') + 'Pass' if found[name]['passed'] else icon('bad') + 'Fail'}</td>"
                                if name in found else "<td>Not run</td>" for found in columns)
                observed = check.get("observed")
                problems = observed.get("problems", []) if isinstance(observed, dict) and not check["passed"] else []
                why = f"<ul>{''.join(f'<li>{clean(problem)}</li>' for problem in problems)}</ul>" if problems else ""
                label = CHECKS.get(name, sentence(name)[:-1])
                rows.append(f"<tr><td>{clean(label)}{why}</td>{cells}</tr>")
            head = "".join(f"<th>{title}</th>" for title in ("Before", "After", "With Stripe")[:len(columns)])
            parts.append(f'<h4>Every check</h4><div class="scroll"><table><thead><tr><th>Check</th>{head}</tr></thead><tbody>'
                         f"{''.join(rows)}</tbody></table></div>")
        for entry in rejected_fixes(self.directory):
            parts.append(f"<h4>A fix the verifier rejected</h4><p>It failed: {clean(', '.join(entry['failed_checks']))}.</p>"
                         + diff(read(self.directory / entry["directory"] / "patch.diff")))
        brief = read(self.directory / "repair-brief.md")
        if brief:
            parts.append(f'<h4>Omega\'s full notes for Tirion</h4><div class="brief">{prose(brief)}</div>')
        return f"<details><summary>Technical details</summary>{''.join(parts)}</details>" if parts else ""

    def window(self):
        """The story of the case, which opens on top of the wall."""
        near = "".join(f'<a href="#case-{number}">{text}</a>' if 0 < number <= self.total else "<span></span>"
                       for number, text in ((self.position - 1, "Previous case"), (self.position + 1, "Next case")))
        lead_in = "The customer said" if self.before else "This case"
        took = f" in {self.took}" if self.kind == "good" else ""
        return (f'<dialog id="{self.anchor}" aria-labelledby="{self.anchor}-title"><div class="bar"><span>Case {self.position} '
                f'of {self.total}{", " + clean(self.api) if self.api else ""}</span><span class="status">{icon(self.kind)}'
                f'{self.outcome}{took}</span><button type="button" class="close">Close</button></div><div class="story">'
                f'<p class="who">{lead_in}</p><h2 id="{self.anchor}-title">{clean(self.said)}</h2>{self.story()}'
                f'{self.details()}<nav>{near}</nav></div></dialog>')


class Timeline:
    def __init__(self, run, plan, cases):
        self.run, self.plan, self.cases = run, plan, cases
        self.length = max(_seconds(run.end, run.start), 1)

    def at(self, moment):
        return min(max(_seconds(moment, self.run.start) / self.length * 100, 0), 100)

    def ticks(self):
        step = next((step for step in TICKS if self.length / step <= 8), TICKS[-1])
        for seconds in range(0, int(self.length) + 1, step):
            label = (f"{seconds // 3600}h" if step >= 3600 else f"{seconds // 60}m" if step >= 60 else f"{seconds}s")
            yield seconds / self.length * 100, "Start" if seconds == 0 else label

    def marks(self):
        """One mark per case, moved to a lower row if it would touch an earlier one."""
        ends, marks = [], []
        for view in self.cases:
            if view.row is None:
                continue
            start = self.at(view.row["enqueued_at"])
            width = self.at(view.row["updated_at"] if view.settled else self.run.end) - start
            left = min(start, 100 - MARK / PLOT_WIDTH * 100)
            row = next((row for row, end in enumerate(ends) if end + 0.6 <= left), len(ends))
            ends[row:row + 1] = [left + max(width, MARK / PLOT_WIDTH * 100)]
            added = length(_seconds(view.row["enqueued_at"], self.run.start))
            tip = f"Case {view.position}: {view.said}\n{view.outcome}{f' in {view.took}' if view.took else ''}, added {added} in"
            marks.append(f'<a class="mark {view.kind}" href="#{view.anchor}" style="left:{left:.2f}%;width:{width:.2f}%;'
                         f'top:{row * ROW + 6}px" data-tip="{clean(tip)}" aria-label="{clean(tip)}"></a>')
        return "".join(marks), max(len(ends), 1) * ROW + 10

    def faults(self):
        """The planned faults as (class, left, width, what to say)."""
        run = self.run
        if run.killed:
            back = f", back in {length(_seconds(run.resumed['at'], run.killed['at']))}" if run.resumed else ""
            yield "crash", self.at(run.killed["at"]), 0, f"Worker killed{back}"
        if run.down:
            until = run.up["at"] if run.up else run.end
            left = self.at(run.down["at"])
            yield "outage", left, self.at(until) - left, f"Omega down for {length(_seconds(until, run.down['at']))}"

    def heartbeat(self):
        """A line for as long as heartbeats kept coming, and a gap in red wherever they stopped."""
        parts, limit, since = [], self.plan["max_heartbeat_gap_seconds"], self.run.beats[0]
        spans = []
        for before, after in zip(self.run.beats, self.run.beats[1:]):
            if _seconds(after, before) > limit:
                spans += [("alive", since, before), ("silent", before, after)]
                since = after
        spans.append(("alive", since, self.run.beats[-1]))
        for kind, start, end in spans:
            left = self.at(start)
            parts.append(f'<span class="{kind}" style="left:{left:.2f}%;width:{self.at(end) - left:.2f}%;top:9px"></span>')
        return "".join(parts)

    def render(self):
        ticks = list(self.ticks())
        grid = "".join(f'<span class="grid" style="left:{left:.2f}%"></span>' for left, _ in ticks)
        faults = list(self.faults())
        behind = grid + "".join(f'<span class="{kind}" style="left:{left:.2f}%;width:{width:.2f}%;top:0;bottom:0"></span>'
                                for kind, left, width, _ in faults)
        notes = "".join(f'<span class="note{" end" if left > 70 else ""}" style="left:{left:.2f}%;top:{row * 20}px">{text}</span>'
                        for row, (_, left, _, text) in enumerate(faults))
        marks, height = self.marks()
        axis = "".join(f'<span class="tick" style="left:{left:.2f}%">{label}</span>' for left, label in ticks)
        kinds = {view.kind for view in self.cases if view.row}
        legend = "".join(f'<li><span class="mark {kind}"></span>{label}</li>' for kind, label in (
            ("good", "Fixed"), ("held", "Correctly left alone"), ("bad", "Not as expected"), ("busy", "In progress"))
            if kind in kinds)
        return (f'<ul class="legend">{legend}</ul><div class="scroll"><div class="timeline">'
                f'<span></span><div class="plot" style="height:{len(faults) * 20 + 4}px">{notes}</div>'
                f'<span class="name">Cases</span><div class="plot" style="height:{height}px">{behind}{marks}</div>'
                f'<span class="name">Heartbeat</span><div class="plot" style="height:24px">{behind}{self.heartbeat()}</div>'
                f'<span></span><div class="plot" style="height:22px">{axis}</div></div></div>')


def lead(run, cases):
    fixed = [view for view in cases if view.kind == "good"]
    held = sum(view.kind == "held" for view in cases)
    apis = sorted({view.api for view in fixed if view.api})
    names = " and ".join([", ".join(apis[:-1]), apis[-1]] if len(apis) > 1 else apis)
    people = "no human help" if not run.humans else f"{run.humans} human action{'s' * (run.humans > 1)}"
    ran = "has been running" if run.state == "RUNNING" else "ran"
    text = (f"Samaritan {ran} for {length(_seconds(run.end, run.start))} with {people}. It repaired {len(fixed)} broken "
            f"{names + ' ' if names else ''}integration{'s' * (len(fixed) != 1)}")
    if held:
        text += f" and correctly left {held} other case{'s' * (held != 1)} alone"
    survived = [words for happened, words in ((run.resumed, "a killed worker"), (run.up, "an Omega outage")) if happened]
    return text + "." + (f" It also got through {' and '.join(survived)}." if survived else "")


def limits(run, plan, cases):
    kinds = len({view.case["scenario"] for view in cases if view.kind == "good"})
    yield (f"The bugs were planted in sample apps for this test: {kinds} different ones, some of them used more than once."
           if kinds != sum(view.kind == "good" for view in cases) else "The bugs were planted in sample apps for this test.")
    if run.killed or run.down:
        yield "The crash and the outage were caused by the test on purpose. They were not natural failures."
    if run.stripe:
        yield "Fixes were confirmed with real payments in Stripe's test mode, not with live ones."
    elif any(not case.get("project") for case in plan["cases"].values()):
        yield "Stripe repairs were checked with an offline test double, not with Stripe."
    if any(case.get("project") for case in plan["cases"].values()):
        yield "Repairs for other APIs were checked with local stand-ins, not with the real services."
    if run.unplanned:
        yield f"The worker also restarted {run.unplanned} more time{'s' * (run.unplanned > 1)}, which was not planned."


def day(moment):
    when = datetime.fromisoformat(moment)
    return f"{when.day} {when:%B %Y}, {when:%H:%M}"


def render_page(queue, plan, *, running=True):
    run = judge_run(queue, plan, running=running)
    cases = [CaseView(run, plan, queue, number, case_id) for number, case_id in enumerate(plan["cases"], 1)]
    repairs = [view for view in cases if view.case["expected"] == "solved"]
    met = {"met": "good", "NOT MET": "bad", "not yet": "busy"}
    until = "now" if run.state == "RUNNING" else datetime.fromisoformat(run.end).strftime("%H:%M UTC")
    explain = {"STOPPED": "<p class=\"lead\">The run died before its planned end, so only the time up to its last sign of "
                          "life counts.</p>",
               "RUNNING": f"<p class=\"lead\">This copy was saved at {day(run.end)} UTC. If that is more than a few minutes "
                          "ago, the run may have ended since.</p>"}.get(run.state, "")
    fixed = sum(view.kind == "good" for view in repairs)
    body = f"""<header><div class="top"><strong>Samaritan</strong><span>Unattended run, {day(run.start)} to {until}</span></div>
<p class="verdict">{icon(VERDICTS[run.state])}{run.state.capitalize()}</p>
<h1>{fixed} of {len(repairs)} fixed</h1><p class="lead">{clean(lead(run, cases))}</p>{explain}</header>
<section><p class="hint">Each box is one customer's problem. Select one to see what was wrong and how it was fixed.</p>
<div class="wall">{''.join(view.box() for view in cases)}</div></section>
<section><h2>What happened when</h2>{Timeline(run, plan, cases).render()}</section>
<section><h2>What it had to do to pass</h2><ul class="checks">{''.join(
    f'<li>{icon(met[result])}<span>{clean(short(text))}</span><span class="state">{result.capitalize()}</span></li>'
    for text, result in run.criteria)}</ul></section>
<section><h2>What this run does not show</h2><ul class="limits">{''.join(
    f'<li>{clean(text)}</li>' for text in limits(run, plan, cases))}</ul></section>
{''.join(view.window() for view in cases)}"""
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        title=f"Samaritan: unattended run {run.state.lower()}", body=body)
