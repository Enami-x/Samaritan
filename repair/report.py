"""Build a point-in-time morning report from queue state and case evidence."""

import json
from collections import Counter

from .queue import timestamp


ARTIFACTS = ("patch.diff", "baseline.json", "patched.json", "checkpoint.json", "restart.jsonl")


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


def morning_report(queue):
    cases = queue.cases()
    counts = Counter(row["status"] for row in cases)
    lines = ["# Samaritan morning report", "", f"Generated: {timestamp()}", "",
             " · ".join(f"{counts[status]} {status}" for status in
                        ("solved", "failed", "blocked", "running", "queued")), ""]
    for row in cases:
        case_id, status = row["case_id"], row["status"]
        directory = queue.evidence / case_id
        lines += [f"## {case_id} — {status}", "", f"- Enqueued: {row['enqueued_at']}",
                  f"- Last update: {row['updated_at']}; attempts claimed: {row['attempts']}",
                  f"- Baseline: {proof_summary(directory / 'baseline.json')}",
                  f"- Candidate: {proof_summary(directory / 'patched.json')}"]
        for name in ARTIFACTS:
            if (directory / name).is_file():
                lines.append(f"- `{queue.evidence.name}/{case_id}/{name}`")
        if not (directory / "patch.diff").is_file():
            lines.append("- Patch: none")
        if row["blocker"] == "approval" or not row["approved"]:
            lines += ["- Human action: obtain customer approval for this project, then record it with "
                      f"`python3 -m repair queue approve {case_id}`."]
        elif status == "blocked":
            reason = " ".join((row["reason"] or "No reason recorded.").splitlines())
            lines += [f"- Blocker: {reason}", f"- Human action: resolve the blocker, then run "
                      f"`python3 -m repair queue retry {case_id}`."]
        elif status == "failed":
            lines += ["- Human action: inspect the failed independent checks and review the candidate diff."]
        lines.append("")
    if not cases:
        lines.append("No cases have been enqueued.")
    return "\n".join(lines).rstrip() + "\n"
