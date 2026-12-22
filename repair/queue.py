"""Persistent intake and single-worker scheduling for synthetic repair cases."""

import fcntl
import json
import os
import signal
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from threading import Event, Thread

from verifier.provider import ProofBlocked

from .report import morning_report
from .scenarios import DEFAULT_SCENARIO, SCENARIOS
from .state import Blocked, Case, NotReproduced, Retryable, atomic_write, timestamp
from .workers import ROOT
from .workflow import run_case


APPROVAL_REASON = "Customer approval to work on this project is missing."
QUEUE_DB = ".queue/cases.sqlite3"
REPORT_FILE = "morning-report.md"
RETRY_STEPS = (1, 2, 4, 8, 15)  # Multiples of the retry base: about half an hour at the default minute.
MAX_ATTEMPTS = 10  # A case that keeps taking the worker down with it must not do so all night.
ADDED_COLUMNS = {
    "scenario": f"TEXT NOT NULL DEFAULT '{DEFAULT_SCENARIO}'",
    "retries": "INTEGER NOT NULL DEFAULT 0",
    "retry_at": "TEXT",
}


class Queue:
    def __init__(self, evidence):
        self.evidence = evidence
        try:
            self.label = evidence.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            self.label = evidence.name
        self.command = "python3 -m repair queue" + ("" if self.label == "evidence" else f" --evidence {self.label}")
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
        self._add_missing_columns()

    def _add_missing_columns(self):
        """Upgrade a queue created before scenarios and automatic retries existed."""
        def missing():
            present = {row["name"] for row in self.db.execute("PRAGMA table_info(jobs)")}
            return [name for name in ADDED_COLUMNS if name not in present]

        if missing():
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                for name in missing():
                    self.db.execute(f"ALTER TABLE jobs ADD COLUMN {name} {ADDED_COLUMNS[name]}")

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

    def enqueue(self, case_id, *, scenario=DEFAULT_SCENARIO, requires_approval=False):
        case = Case(self.evidence, case_id)
        if scenario not in SCENARIOS:
            raise Blocked(f"Unknown scenario {scenario}. Choose from: {', '.join(SCENARIOS)}.")
        now = timestamp()
        with case.locked(), self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM jobs WHERE case_id = ?", (case_id,)).fetchone():
                raise Blocked(f"Case {case_id} is already queued; use its existing ID to inspect or retry it.")
            if (case.path / "checkpoint.json").exists():
                raise Blocked(f"Case {case_id} already has a single-case checkpoint. Choose a fresh queue ID.")
            self.db.execute("INSERT INTO jobs (case_id, status, approved, enqueued_at, updated_at, scenario) "
                            "VALUES (?, 'queued', ?, ?, ?, ?)", (case_id, not requires_approval, now, now, scenario))
            return self._record("enqueued", case_id, scenario=scenario, requires_approval=requires_approval)

    def requeue(self, case_id, *, approve=False):
        """Only human approval can release the approval prerequisite."""
        Case(self.evidence, case_id)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if approve:
                changed = self.db.execute("UPDATE jobs SET approved = 1, status = 'queued', updated_at = ?, "
                                          "retries = 0, retry_at = NULL, blocker = NULL, reason = NULL WHERE case_id = ? AND approved = 0 "
                                          "AND status IN ('queued', 'blocked')", (timestamp(), case_id))
            else:
                changed = self.db.execute("UPDATE jobs SET status = 'queued', updated_at = ?, "
                                          "retries = 0, retry_at = NULL, blocker = NULL, reason = NULL WHERE case_id = ? AND approved = 1 "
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
            rows = self.db.execute("SELECT case_id, attempts FROM jobs WHERE status = 'running' "
                                   "ORDER BY seq").fetchall()
            events = []
            for case_id, attempts in rows:
                worn_out = attempts >= MAX_ATTEMPTS
                status, blocker, reason = (("blocked", "repair", f"The worker stopped during this case; it was "
                                            f"claimed {attempts} times.") if worn_out else ("queued", None, None))
                self.db.execute("UPDATE jobs SET status = ?, updated_at = ?, blocker = ?, reason = ? "
                                "WHERE case_id = ?", (status, timestamp(), blocker, reason, case_id))
                events.append(self._record("abandoned" if worn_out else "recovered", case_id))
            return events

    def claim(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM jobs WHERE status = 'queued' AND (retry_at IS NULL OR "
                                  "retry_at <= ?) ORDER BY seq LIMIT 1", (timestamp(),)).fetchone()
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

    def retry_later(self, case_id, seconds, reason):
        """Put a claimed case back without a human; other cases go ahead while it waits."""
        due = (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="milliseconds")
        with self.db:
            changed = self.db.execute("UPDATE jobs SET status = 'queued', updated_at = ?, retries = retries + 1, "
                                      "retry_at = ?, reason = ? WHERE case_id = ? AND status = 'running'",
                                      (timestamp(), due, reason, case_id))
            if changed.rowcount != 1:
                raise Blocked(f"Cannot retry an unclaimed case: {case_id}.")
            return self._record("retry_scheduled", case_id, retry_at=due, reason=reason)

    def contains(self, case_id):
        return self.db.execute("SELECT 1 FROM jobs WHERE case_id = ?", (case_id,)).fetchone() is not None

    def cases(self):
        return self.db.execute("SELECT * FROM jobs ORDER BY seq").fetchall()

    def events(self):
        for row in self.db.execute("SELECT * FROM events ORDER BY seq"):
            yield {"at": row["at"], "case": row["case_id"], "event": row["event"], **json.loads(row["detail"])}


def emit(event):
    print(json.dumps(event), flush=True)


def process_case(queue, row, *, retry_base=None, provider="offline"):
    """Run one claimed case. Without a retry base, a temporary failure waits for a human like any other."""
    case = Case(queue.evidence, row["case_id"])
    try:
        with case.locked():
            try:
                if not row["approved"]:
                    case.log("blocked", reason=APPROVAL_REASON)
                    return queue.finish(case.id, "blocked", blocker="approval", reason=APPROVAL_REASON)
                code = run_case(case, scenario=row["scenario"], provider=provider)
            except NotReproduced as exc:
                case.log("blocked", reason=str(exc))
                return queue.finish(case.id, "blocked", blocker="not_reproduced", reason=str(exc))
            except Retryable as exc:
                if retry_base is not None and row["retries"] < len(RETRY_STEPS):
                    case.log("retrying_later", reason=str(exc))
                    return queue.retry_later(case.id, RETRY_STEPS[row["retries"]] * retry_base, str(exc))
                case.log("blocked", reason=str(exc))
                return queue.finish(case.id, "blocked", blocker="repair", reason=str(exc))
            except Exception as exc:  # One bad case must not stop the others from being processed.
                known = isinstance(exc, (Blocked, ProofBlocked, OSError))
                reason = str(exc) if known else f"Unexpected {exc.__class__.__name__}: {exc}"
                case.log("blocked", reason=reason)
                return queue.finish(case.id, "blocked", blocker="repair", reason=reason)
            if code not in (0, 1):
                raise Blocked(f"Unexpected repair exit code {code}; inspect the case log.")
            return queue.finish(case.id, "solved" if code == 0 else "failed")
    except (Blocked, OSError) as exc:
        return queue.finish(case.id, "blocked", blocker="repair", reason=str(exc))


def write_report(queue):
    """Leave the current morning report on disk. A failed write is logged, never raised."""
    path = f"{queue.label}/{REPORT_FILE}"
    try:
        atomic_write(queue.evidence / REPORT_FILE, morning_report(queue).encode("utf-8"))
    except OSError as exc:
        return queue.record("report_failed", path=path, reason=str(exc))
    return queue.record("report_written", path=path)


@contextmanager
def heartbeat(evidence, seconds):
    """Record that this process is alive, from its own thread so long agent calls do not hide it."""
    done = Event()

    def beat():
        with Queue.open(evidence) as queue:
            while True:
                try:
                    queue.record("heartbeat", pid=os.getpid())
                except sqlite3.Error:
                    pass  # A missed beat shows up as a gap in the report.
                if done.wait(seconds):
                    return

    thread = Thread(target=beat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()


def work(queue, stop, *, drain=False, poll_seconds=2, retry_base=60, heartbeat_seconds=60, provider="offline"):
    """Process cases until told to stop. A drain does not wait for retries; it leaves them to a human."""
    with queue.worker_lock():
        emit(queue.record("worker_started", pid=os.getpid(), drain=drain))
        try:
            with heartbeat(queue.evidence, heartbeat_seconds):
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
                    emit(process_case(queue, row, retry_base=None if drain else retry_base,
                                      provider=provider))
        finally:
            emit(queue.record("worker_stopped", pid=os.getpid()))
            emit(write_report(queue))


def run_worker(queue, *, drain, **options):
    stop = Event()

    def request_stop(_signum, _frame):
        stop.set()

    handlers = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        work(queue, stop, drain=drain, **options)
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
