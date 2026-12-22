"""python3 -m repair --case <id> runs or resumes one case."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from verifier.provider import ProofBlocked

from .queue import QUEUE_DB, Queue, emit, run_worker
from .report import morning_report
from .state import Blocked, Case
from .workers import ROOT
from .workflow import run_case


def queue_main(argv):
    parser = argparse.ArgumentParser(prog="python3 -m repair queue", description="Manage the persistent repair queue.")
    commands = parser.add_subparsers(dest="command", required=True)
    enqueue = commands.add_parser("enqueue", help="Enqueue the synthetic Stripe webhook repair.")
    enqueue.add_argument("case_id")
    enqueue.add_argument("--requires-approval", action="store_true", help="Customer approval has not been obtained.")
    worker = commands.add_parser("work", help="Process cases as they arrive.")
    worker.add_argument("--drain", action="store_true", help="Exit once there is no queued work.")
    commands.add_parser("approve", help="Record customer approval and release a case.").add_argument("case_id")
    commands.add_parser("retry", help="Requeue a blocked, already-approved case.").add_argument("case_id")
    commands.add_parser("report", help="Print the current morning report as Markdown.")
    commands.add_parser("events", help="Print durable queue activity as JSON lines.")
    args = parser.parse_args(argv)
    try:
        with Queue.open(ROOT / "evidence") as queue:
            if args.command == "enqueue":
                emit(queue.enqueue(args.case_id, requires_approval=args.requires_approval))
            elif args.command in ("approve", "retry"):
                emit(queue.requeue(args.case_id, approve=args.command == "approve"))
            elif args.command == "work":
                run_worker(queue, drain=args.drain)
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
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use 'queue --help' for overnight queue commands.")
    parser.add_argument("--case", required=True, help="Case ID; reuse it to resume.")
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
                return run_case(case, worker_dir=args.worker_dir, wait_after_patch=args.wait_after_patch)
            except (Blocked, ProofBlocked, OSError, json.JSONDecodeError) as exc:
                case.log("blocked", reason=str(exc))
                return 2
    except (Blocked, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
