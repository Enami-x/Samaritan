"""Build point-in-time reports from queue state and case evidence."""

import json
from collections import Counter
from datetime import datetime
from types import SimpleNamespace

from .state import timestamp


ARTIFACTS = ("patch.diff", "baseline.json", "patched.json", "sandbox.json", "checkpoint.json", "restart.jsonl")


def proof_summary(path):
    if not path.is_file():
        return "not run"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        result, = report["results"]
        checks = result["checks"]
        if result["status"] == "blocked":
            return f"blocked ({result.get('reason', 'no reason recorded')})"
        if not checks or any(type(check["passed"]) is not bool for check in checks):
            return "invalid evidence"
        failed = [check["check"] for check in checks if not check["passed"]]
        score = f"{len(checks) - len(failed)}/{len(checks)} ({report['provider']})"
        return f"{score}; failed: {', '.join(failed)}" if failed else score
    except (OSError, ValueError, KeyError, TypeError):
        return "unreadable evidence"


def rejected_fixes(directory):
    try:
        return json.loads((directory / "checkpoint.json").read_text(encoding="utf-8")).get("rejected", [])
    except (OSError, ValueError, AttributeError):
        return []


def morning_report(queue):
    cases = queue.cases()
    counts = Counter(row["status"] for row in cases)
    lines = ["# Samaritan morning report", "", f"Generated: {timestamp()}", "",
             " · ".join(f"{counts[status]} {status}" for status in
                        ("solved", "failed", "blocked", "running", "queued")), ""]
    for row in cases:
        case_id, status = row["case_id"], row["status"]
        directory = queue.evidence / case_id
        lines += [f"## {case_id} — {status}", "", f"- Scenario: {row['scenario']}",
                  f"- Enqueued: {row['enqueued_at']}",
                  f"- Last update: {row['updated_at']}; attempts claimed: {row['attempts']}; "
                  f"automatic retries: {row['retries']}",
                  f"- Baseline: {proof_summary(directory / 'baseline.json')}",
                  f"- Candidate: {proof_summary(directory / 'patched.json')}"]
        if (directory / "sandbox.json").is_file():
            lines.append(f"- Candidate against Stripe: {proof_summary(directory / 'sandbox.json')}")
        for entry in rejected_fixes(directory):
            lines.append(f"- Earlier fix rejected by the verifier; failed: {', '.join(entry['failed_checks'])}; "
                         f"kept in `{queue.label}/{case_id}/{entry['directory']}`")
        for name in ARTIFACTS:
            if (directory / name).is_file():
                lines.append(f"- `{queue.label}/{case_id}/{name}`")
        if not (directory / "patch.diff").is_file():
            lines.append("- Patch: none")
        reason = " ".join((row["reason"] or "No reason recorded.").splitlines())
        if row["blocker"] == "approval" or not row["approved"]:
            lines += ["- Human action: obtain customer approval for this project, then record it with "
                      f"`{queue.command} approve {case_id}`."]
        elif row["blocker"] == "not_reproduced":
            lines += [f"- Finding: {reason}", "- Human action: ask the customer for an example of the failure."]
        elif status == "queued" and row["retry_at"]:
            lines += [f"- Retrying automatically after {row['retry_at']}: {reason}"]
        elif status == "blocked":
            lines += [f"- Blocker: {reason}", f"- Human action: resolve the blocker, then run "
                      f"`{queue.command} retry {case_id}`."]
        elif status == "failed":
            lines += ["- Human action: inspect the failed independent checks and review the candidate diff."]
        lines.append("")
    if not cases:
        lines.append("No cases have been enqueued.")
    return "\n".join(lines).rstrip() + "\n"


def _seconds(later, earlier):
    return (datetime.fromisoformat(later) - datetime.fromisoformat(earlier)).total_seconds()


def _length(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes // 60}h {minutes % 60:02}m" if minutes >= 60 else f"{minutes}m {seconds:02}s"


def _stripe_status(path):
    """The verdict in a saved report, but only if Stripe's sandbox supplied its evidence."""
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        return report["status"] if report["provider"] == "stripe-sandbox" else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def judge_run(queue, plan, *, running=True):
    """Judge an unattended run from its recorded events.

    A run that was killed cannot record that it ended, so the caller says whether its process still exists.
    """
    events, rows = list(queue.events()), {row["case_id"]: row for row in queue.cases()}

    def named(*names):
        return [item for item in events if item["event"] in names]

    start = plan["started_at"]
    finished = next(iter(named("run_finished")), None)
    died = not finished and not running
    # Time after the last recorded event is not time the run can claim.
    end = finished["at"] if finished else events[-1]["at"] if died and events else start if died else timestamp()
    # Only the worker's own heartbeats count as proof that it was alive.
    beats = [start, *(item["at"] for item in named("heartbeat")), end]
    gap, gap_from = max((_seconds(after, before), before) for before, after in zip(beats, beats[1:]))
    humans = named("approved", "requeued")
    faults = {item["fault"]: item for item in named("planned_fault")}
    killed, down, up = (faults.get(name) for name in ("worker_killed", "omega_outage_started", "omega_outage_ended"))
    resumed = killed and next((item for item in named("recovered") if item["at"] > killed["at"]
                               and item["case"] == plan["kill"]), None)
    hit = {item["case"] for item in named("retry_scheduled") if down and item["at"] >= down["at"]
           and (up is None or item["at"] <= up["at"])}
    actual = {}
    for case_id in plan["cases"]:
        row = rows.get(case_id)
        actual[case_id] = ("not added" if row is None else f"blocked: {row['blocker']}"
                           if row["status"] == "blocked" else row["status"])
    as_expected = [case_id for case_id, case in plan["cases"].items() if actual[case_id] == case["expected"]]
    settled = [case_id for case_id in plan["cases"] if case_id in rows
               and rows[case_id]["status"] not in ("queued", "running")]
    wrong = [case_id for case_id in settled if case_id not in as_expected]
    max_gap = plan["max_heartbeat_gap_seconds"]
    rejected = sum(len(rejected_fixes(queue.evidence / case_id)) for case_id in plan["cases"])
    ran, required = _seconds(end, start), plan["required_minutes"] * plan["minute_seconds"]
    restarts = named("worker_restarted")
    unplanned = len(restarts) - (1 if killed and restarts else 0)
    criteria = [  # (met, can no longer be met, text)
        (ran >= required, False, f"Ran for {_length(ran)}; at least {_length(required)} is required"),
        (gap <= max_gap, gap > max_gap,
         f"Longest gap between worker heartbeats: {_length(gap)}, {_length(_seconds(gap_from, start))} in"),
        (not humans, bool(humans), f"Human actions during the run: {len(humans)}"),
        (len(as_expected) == len(actual), bool(wrong), f"Cases that ended as expected: {len(as_expected)} of {len(actual)}"),
        (bool(resumed), False, "Planned fault: worker killed during a repair, " + (
            f"and the case resumed {_length(_seconds(resumed['at'], killed['at']))} later" if resumed
            else "not recovered yet" if killed else "not triggered yet")),
        (bool(hit and up), False, "Planned fault: Omega unavailable" + (
            f" for {_length(_seconds(up['at'], down['at']))}; cases it hit and retried: {len(hit)}" if up
            else ", still active" if down else ", not triggered yet")),
    ]
    stripe = plan.get("provider") == "stripe"
    if stripe:
        repairs = [case_id for case_id, case in plan["cases"].items()
                   if case["expected"] == "solved" and not case.get("project")]
        confirmed = [case_id for case_id in repairs
                     if _stripe_status(queue.evidence / case_id / "baseline.json") == "fail"
                     and _stripe_status(queue.evidence / case_id / "sandbox.json") == "pass"]
        criteria.append((len(confirmed) == len(repairs), False, "Bugs reproduced and fixes confirmed against Stripe's "
                         f"sandbox: {len(confirmed)} of {len(repairs)}"))
    passed = bool(finished) and all(ok for ok, _, _ in criteria)
    state = "STOPPED" if died else "RUNNING" if not finished else "PASSED" if passed else "FAILED"
    return SimpleNamespace(
        state=state, passed=passed, start=start, end=end, finished=finished, died=died, events=events, rows=rows,
        criteria=[(text, "met" if ok else "NOT MET" if finished or died or lost else "not yet")
                  for ok, lost, text in criteria],
        actual=actual, settled=settled, wrong=wrong, beats=beats, gap=gap, humans=len(humans), killed=killed,
        resumed=resumed, down=down, up=up, rejected=rejected, retries=len(named("retry_scheduled")),
        restarts=len(restarts), unplanned=unplanned, stripe=stripe)


def run_report(queue, plan, *, running=True):
    """Return the verdict on an unattended run as Markdown, and whether it passed."""
    run = judge_run(queue, plan, running=running)
    start, finished, rows = run.start, run.finished, run.rows
    lines = [f"# Unattended run: {run.state}", "",
             f"Plan: {plan['name']}. Started {start}. "
             f"{'Finished' if finished else 'Last sign of life' if run.died else 'Now'} {run.end}."]
    if run.died:
        lines.append("The run died before its planned end: its process is gone and it recorded nothing more.")
    elif not finished:
        lines.append("In a saved copy older than a few minutes, RUNNING may be out of date: "
                     "`python3 -m repair unattended --status` checks.")
    if finished and finished["early"]:
        lines.append("The run was stopped before its planned end.")
    lines += ["", "| Requirement | Result |", "| --- | --- |"]
    lines += [f"| {text} | {result} |" for text, result in run.criteria]
    lines += ["", f"Heartbeats: {len(run.beats) - 2}. Automatic retries: {run.retries}. "
              f"Worker restarts: {run.restarts}, of which unplanned: {run.unplanned}. "
              f"Fixes the verifier rejected and the agents had to redo: {run.rejected}. Both faults were planned by "
              "this test, not natural failures. " + ("Payments were real Stripe test-mode payments, not live ones."
              if run.stripe
              else "Stripe repairs were checked with the offline test double, not Stripe.")
              + (" Repairs for other APIs were checked with local stand-ins, not the real APIs."
                 if any(case.get("project") for case in plan["cases"].values()) else ""), "",
              "| Case | Added | Took | Attempts | Rejected fixes | Expected | Actual |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for case_id, case in plan["cases"].items():
        row = rows.get(case_id)
        if row is None:
            lines.append(f"| {case_id} | not yet | | | | {case['expected']} | |")
            continue
        took = _length(_seconds(row["updated_at"], row["enqueued_at"])) if case_id in run.settled else ""
        mark = " (unexpected)" if case_id in run.wrong else ""
        lines.append(f"| {case_id} | {_length(_seconds(row['enqueued_at'], start))} | {took} | {row['attempts']} | "
                     f"{len(rejected_fixes(queue.evidence / case_id))} | {case['expected']} | {run.actual[case_id]}{mark} |")
    return "\n".join(lines) + "\n\n" + morning_report(queue).replace("# Samaritan morning report", "# Case details", 1), run.passed
