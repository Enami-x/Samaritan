"""Filesystem checkpoints owned by the orchestrator, never the repair worker."""

import fcntl
import hashlib
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile


STAGES = ("baseline", "investigation", "patch", "verification", "sandbox")  # The last needs the Stripe provider.


class Blocked(Exception):
    """A run cannot advance with current evidence or access."""


class Retryable(Blocked):
    """A tool or agent did not deliver; the same stage may work later without a human."""


class NotReproduced(Blocked):
    """The customer's app passed every check, so there is no failure to repair."""


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def atomic_write(path, content):
    with NamedTemporaryFile(dir=path.parent, mode="wb", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temporary, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            temporary.unlink(missing_ok=True)


def digest(paths):
    sha = hashlib.sha256()
    for path in paths:
        blob = path.read_bytes()
        sha.update(str(len(blob)).encode() + b":" + blob)
    return sha.hexdigest()


class Case:
    def __init__(self, root, case_id):
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", case_id) is None:
            raise Blocked("Case ID must be 1–64 ASCII letters, digits, hyphens, or underscores.")
        self.id = case_id
        self.path = root / case_id

    @contextmanager
    def locked(self):
        self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.path / ".lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Blocked(f"Case {self.id} is already running.") from None
            yield

    def text(self, name, content):
        atomic_write(self.path / name, content.encode("utf-8"))

    def json(self, name, value):
        self.text(name, json.dumps(value, indent=2) + "\n")

    def load(self, name):
        return json.loads((self.path / name).read_text(encoding="utf-8"))

    def state(self):
        try:
            state = self.load("checkpoint.json")
        except FileNotFoundError:
            return {"case": self.id, "completed": {}}
        if state["case"] != self.id or list(state["completed"]) != list(STAGES[:len(state["completed"])]):
            raise Blocked("Checkpoint does not belong to this case or has invalid stage order.")
        return state

    def checkpoint(self, state, stage, **evidence):
        timestamp = self.log("checkpoint_preparing", stage=stage)
        state["completed"][stage] = {"at": timestamp, **evidence}
        self.json("checkpoint.json", state)
        self.log("checkpoint_saved", stage=stage, **evidence)

    def log(self, event, **details):
        at = timestamp()
        line = json.dumps({"at": at, "case": self.id, "pid": os.getpid(), "event": event, **details})
        with (self.path / "restart.jsonl").open("a", encoding="utf-8") as log:
            log.write(line + "\n")
            log.flush()
            os.fsync(log.fileno())
        print(line, flush=True)
        return at
