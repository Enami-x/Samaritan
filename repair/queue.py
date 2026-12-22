"""Persistent intake and single-worker scheduling for synthetic repair cases."""

import fcntl
import json
import os
import signal
import sqlite3
from contextlib import closing, contextmanager
from threading import Event

from verifier.provider import ProofBlocked

from .report import morning_report
from .state import Blocked, Case, atomic_write, timestamp
from .workflow import run_case


APPROVAL_REASON = "Customer approval to work on this project is missing."
QUEUE_DB = ".queue/cases.sqlite3"
REPORT_FILE = "morning-report.md"


class Queue:
    def __init__(self, evidence):
        self.evidence = evidence
        self.directory = evidence / ".queue"
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(evidence / QUEUE_DB, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL, approved INTEGER NOT NULL, enqueued_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                blocker TEXT, reason TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY, at TEXT NOT NULL, case_id TEXT,
                event TEXT NOT NULL, detail TEXT NOT NULL
            );
        """)

    @classmethod
    def open(cls, evidence):
        return closing(cls(evidence))

    def close(self):
        self.db.close()

    def _record(self, event, case_id=None, **detail):
        at = timestamp()
        self.db.execute("INSERT INTO events (at, case_id, event, detail) VALUES (?, ?, ?, ?)",
                        (at, case_id, event, json.dumps(detail)))
        return {"at": at, "case": case_id, "event": event, **detail}

    def record(self, event, **detail):
        with self.db:
            entry = self._record(event, **detail)
        return entry

    def enqueue(self, case_id, *, requires_approval=False):
        case = Case(self.evidence, case_id)
        now = timestamp()
        with case.locked(), self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM jobs WHERE case_id = ?", (case_id,)).fetchone():
                raise Blocked(f"Case {case_id} is already queued; use its existing ID to inspect or retry it.")
            if (case.path / "checkpoint.json").exists():
                raise Blocked(f"Case {case_id} already has a single-case checkpoint. Choose a fresh queue ID.")
            self.db.execute("INSERT INTO jobs (case_id, status, approved, enqueued_at, updated_at) "
                            "VALUES (?, 'queued', ?, ?, ?)", (case_id, not requires_approval, now, now))
            return self._record("enqueued", case_id, requires_approval=requires_approval)

    def requeue(self, case_id, *, approve=False):
        """Only human approval can release the approval prerequisite."""
        Case(self.evidence, case_id)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if approve:
                changed = self.db.execute("UPDATE jobs SET approved = 1, status = 'queued', updated_at = ?, "
                                          "blocker = NULL, reason = NULL WHERE case_id = ? AND approved = 0 "
                                          "AND status IN ('queued', 'blocked')", (timestamp(), case_id))
            else:
                changed = self.db.execute("UPDATE jobs SET status = 'queued', updated_at = ?, "
                                          "blocker = NULL, reason = NULL WHERE case_id = ? AND approved = 1 "
                                          "AND status = 'blocked'", (timestamp(), case_id))
            if changed.rowcount != 1:
                action = "awaiting approval" if approve else "blocked with approval already recorded"
                raise Blocked(f"Case {case_id} is not {action}.")
            return self._record("approved" if approve else "requeued", case_id)

    @contextmanager
    def worker_lock(self):
        with (self.directory / "worker.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Blocked("A queue worker is already running for this checkout.") from None
            yield

    def recover(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = self.db.execute("SELECT case_id FROM jobs WHERE status = 'running' ORDER BY seq").fetchall()
            self.db.execute("UPDATE jobs SET status = 'queued', updated_at = ? WHERE status = 'running'",
                            (timestamp(),))
            return [self._record("recovered", row["case_id"]) for row in rows]

    def claim(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM jobs WHERE status = 'queued' ORDER BY seq LIMIT 1").fetchone()
            if row is None:
                return None
            attempt = row["attempts"] + 1
            self.db.execute("UPDATE jobs SET status = 'running', updated_at = ?, attempts = ? WHERE seq = ?",
                            (timestamp(), attempt, row["seq"]))
            return row, self._record("claimed", row["case_id"], attempt=attempt)

    def finish(self, case_id, status, *, blocker=None, reason=None):
        with self.db:
            changed = self.db.execute("UPDATE jobs SET status = ?, updated_at = ?, blocker = ?, reason = ? "
                                      "WHERE case_id = ? AND status = 'running'",
                                      (status, timestamp(), blocker, reason, case_id))
            if changed.rowcount != 1:
                raise Blocked(f"Cannot finish an unclaimed case: {case_id}.")
            detail = {"status": status}
            if blocker is not None:
                detail.update(blocker=blocker, reason=reason)
            return self._record("finished", case_id, **detail)

    def contains(self, case_id):
        return self.db.execute("SELECT 1 FROM jobs WHERE case_id = ?", (case_id,)).fetchone() is not None

    def cases(self):
        return self.db.execute("SELECT * FROM jobs ORDER BY seq").fetchall()

    def events(self):
        for row in self.db.execute("SELECT * FROM events ORDER BY seq"):
            yield {"at": row["at"], "case": row["case_id"], "event": row["event"], **json.loads(row["detail"])}


def emit(event):
    print(json.dumps(event), flush=True)


def process_case(queue, row):
    case = Case(queue.evidence, row["case_id"])
    try:
        with case.locked():
            try:
                if not row["approved"]:
                    case.log("blocked", reason=APPROVAL_REASON)
                    return queue.finish(case.id, "blocked", blocker="approval", reason=APPROVAL_REASON)
                code = run_case(case)
            except (Blocked, ProofBlocked, OSError, ValueError, KeyError) as exc:
                case.log("blocked", reason=str(exc))
                return queue.finish(case.id, "blocked", blocker="repair", reason=str(exc))
            if code not in (0, 1):
                raise Blocked(f"Unexpected repair exit code {code}; inspect the case log.")
            return queue.finish(case.id, "solved" if code == 0 else "failed")
    except (Blocked, OSError) as exc:
        return queue.finish(case.id, "blocked", blocker="repair", reason=str(exc))


def write_report(queue):
    """Leave the current morning report on disk. A failed write is logged, never raised."""
    path = f"{queue.evidence.name}/{REPORT_FILE}"
    try:
        atomic_write(queue.evidence / REPORT_FILE, morning_report(queue).encode("utf-8"))
    except OSError as exc:
        return queue.record("report_failed", path=path, reason=str(exc))
    return queue.record("report_written", path=path)


def work(queue, stop, *, drain=False, poll_seconds=2):
    with queue.worker_lock():
        emit(queue.record("worker_started", pid=os.getpid(), drain=drain))
        try:
            for event in queue.recover():
                emit(event)
            while not stop.is_set():
                claimed = queue.claim()
                if claimed is None:
                    if drain:
                        break
                    stop.wait(poll_seconds)
                    continue
                row, event = claimed
                emit(event)
                emit(process_case(queue, row))
        finally:
            emit(queue.record("worker_stopped", pid=os.getpid()))
            emit(write_report(queue))


def run_worker(queue, *, drain):
    stop = Event()

    def request_stop(_signum, _frame):
        stop.set()

    handlers = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        work(queue, stop, drain=drain)
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
