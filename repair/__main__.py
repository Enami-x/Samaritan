"""python3 -m repair --case <id> runs or resumes one case."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from verifier.provider import ProofBlocked

from .draft import main as draft_main
from .queue import QUEUE_DB, Queue, emit, run_worker
from .report import morning_report
from .scenarios import DEFAULT_SCENARIO, SCENARIOS, project_name
from .state import Blocked, Case
from .unattended import main as unattended_main
from .workers import ROOT
from .workflow import PROVIDERS, run_case


PROJECT_HELP = "Folder with a samaritan.json that describes an app and the HTTP API it uses."


def queue_main(argv):
    parser = argparse.ArgumentParser(prog="python3 -m repair queue", description="Manage the persistent repair queue.")
    parser.add_argument("--evidence", type=Path, help="Queue directory; defaults to evidence/.")
    commands = parser.add_subparsers(dest="command", required=True)
    enqueue = commands.add_parser("enqueue", help="Enqueue a repair of a planted Stripe bug or of a project folder.")
    enqueue.add_argument("case_id")
    bug = enqueue.add_mutually_exclusive_group()
    bug.add_argument("--scenario", choices=SCENARIOS, default=DEFAULT_SCENARIO, help="Which Stripe bug to plant.")
    bug.add_argument("--project", type=Path, help=PROJECT_HELP)
    enqueue.add_argument("--requires-approval", action="store_true", help="Customer approval has not been obtained.")
    worker = commands.add_parser("work", help="Process cases as they arrive.")
    worker.add_argument("--drain", action="store_true", help="Exit once no case is ready, without automatic retries.")
    worker.add_argument("--retry-base", type=float, default=60, help="Seconds before the first automatic retry.")
    worker.add_argument("--heartbeat", type=float, default=60, help="Seconds between recorded heartbeats.")
    worker.add_argument("--provider", choices=PROVIDERS, default="offline",
                        help="Judge repairs with simulated payments or Stripe's sandbox.")
    commands.add_parser("approve", help="Record customer approval and release a case.").add_argument("case_id")
    commands.add_parser("retry", help="Requeue a blocked, already-approved case.").add_argument("case_id")
    commands.add_parser("report", help="Print the current morning report as Markdown.")
    commands.add_parser("events", help="Print durable queue activity as JSON lines.")
    args = parser.parse_args(argv)
    try:
        with Queue.open((args.evidence or ROOT / "evidence").resolve()) as queue:
            if args.command == "enqueue":
                emit(queue.enqueue(args.case_id, scenario=project_name(args.project) if args.project else args.scenario,
                                   requires_approval=args.requires_approval))
            elif args.command in ("approve", "retry"):
                emit(queue.requeue(args.case_id, approve=args.command == "approve"))
            elif args.command == "work":
                run_worker(queue, drain=args.drain, retry_base=args.retry_base, heartbeat_seconds=args.heartbeat,
                           provider=args.provider)
            elif args.command == "events":
                for event in queue.events():
                    emit(event)
            else:
                print(morning_report(queue), end="")
    except (Blocked, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["queue"]:
        return queue_main(argv[1:])
    if argv[:1] == ["draft"]:
        return draft_main(argv[1:])
    if argv[:1] == ["unattended"]:
        return unattended_main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use 'queue --help' for overnight queue commands, "
                                     "'draft --help' to describe a new app, and 'unattended --help' for the timed test.")
    parser.add_argument("--case", required=True, help="Case ID; reuse it to resume.")
    bug = parser.add_mutually_exclusive_group()
    bug.add_argument("--scenario", choices=SCENARIOS, help="Which Stripe bug to plant in a new case.")
    bug.add_argument("--project", type=Path, help=PROJECT_HELP)
    parser.add_argument("--provider", choices=PROVIDERS, help="Simulated payments (default) or Stripe's sandbox.")
    parser.add_argument("--wait-after-patch", action="store_true",
                        help="Wait for a signal immediately after saving a new patch checkpoint.")
    parser.add_argument("--worker-dir", type=Path, help="Optional existing empty directory outside this checkout.")
    args = parser.parse_args(argv)
    try:
        evidence = ROOT / "evidence"
        case = Case(evidence, args.case)
        with case.locked():
            if (evidence / QUEUE_DB).exists():
                with Queue.open(evidence) as queue:
                    if queue.contains(case.id):
                        raise Blocked(f"Case {case.id} is queue-owned. Resume it with 'queue work'.")
            try:
                return run_case(case, scenario=project_name(args.project) if args.project else args.scenario,
                                provider=args.provider, worker_dir=args.worker_dir, wait_after_patch=args.wait_after_patch)
            except (Blocked, ProofBlocked, OSError, json.JSONDecodeError) as exc:
                case.log("blocked", reason=str(exc))
                return 2
    except (Blocked, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
