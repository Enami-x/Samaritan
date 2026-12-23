"""Run the queue for hours with nobody helping: cases keep arriving, planned faults hit, the report judges it.

This process only schedules and supervises. The worker is a separate process, so killing it is a real crash.
"""

import argparse
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Event

from .digest import DIGEST_FILE, compose, mail_problem, send, wanted
from .page import PAGE_FILE, render_page
from .queue import QUEUE_DB, Queue
from .report import run_report
from .scenarios import SCENARIOS
from .state import Blocked, Case, atomic_write, timestamp
from .workers import ROOT
from .workflow import PROVIDERS, blocked_reason


HOME = ROOT / "evidence/unattended"
REPORT_FILE = "report.md"
STOP_GRACE = 2700  # Longer than the slowest case: every agent and verifier call has its own timeout.
MAX_RESTART_DELAY = 300
UNAPPROVED = "missing-approval"
EXAMPLES = "examples/"


@dataclass(frozen=True)
class Plan:
    """Times are minutes from the start. `kill` names the case during whose repair the worker is killed."""
    name: str
    minutes: float
    required_minutes: float
    arrivals: tuple  # (minute, scenario, project folder or UNAPPROVED)
    kill: str
    outage: tuple  # (start, end)

    def cases(self):
        cases = {}
        for number, (minute, scenario) in enumerate(self.arrivals, 1):
            unapproved, project = scenario == UNAPPROVED, scenario.startswith(EXAMPLES)
            planted = "wrong-event-name" if unapproved else scenario
            expected = ("blocked: approval" if unapproved else
                        "solved" if project or SCENARIOS[planted].failing else "blocked: not_reproduced")
            cases[f"{number:02}-{scenario.split('/')[-1]}"] = {
                "minute": minute, "scenario": planted, "requires_approval": unapproved, "expected": expected,
                "project": project}
        if self.kill not in cases:
            raise ValueError(f"The kill target {self.kill} is not one of the planned cases.")
        return cases


FULL = Plan("full", minutes=390, required_minutes=360, arrivals=(
    (0, "wrong-event-name"), (0, UNAPPROVED), (0, "dollars-for-cents"), (0, "double-fulfillment"),
    (20, "fulfills-declined"), (47, "crash-on-payment"), (70, "healthy-app"), (95, "accepts-wrong-amount"),
    (118, "wrong-metadata-key"), (140, "crash-on-redelivery"),
    (150, "double-fulfillment"), (150, "accepts-wrong-currency"),
    (185, "dollars-for-cents"), (215, "accepts-wrong-amount"),
    (241, "fulfills-declined"), (243, "crash-on-payment"),
    (330, "wrong-event-name"), (330, "healthy-app"), (330, "double-fulfillment"), (330, "accepts-wrong-currency"),
    (355, "crash-on-redelivery"), (370, "wrong-metadata-key"),
), kill="11-double-fulfillment", outage=(240, 250))

REHEARSAL = Plan("rehearsal", minutes=20, required_minutes=19.5, arrivals=(
    (0, "wrong-event-name"), (0, UNAPPROVED), (0, "dollars-for-cents"), (0, "double-fulfillment"),
    (3, "fulfills-declined"), (3, "crash-on-payment"), (5, "healthy-app"),
    (6, "accepts-wrong-amount"), (6, "accepts-wrong-currency"),
    (10.2, "wrong-metadata-key"), (13.5, "crash-on-redelivery"),
), kill="08-accepts-wrong-amount", outage=(10, 12))

MIXED = Plan("mixed", minutes=20, required_minutes=19.5, arrivals=(
    (0, "examples/github-issues"), (0, UNAPPROVED), (0, "examples/slack-alerts"), (0, "examples/google-calendar"),
    (3, "double-fulfillment"), (3, "examples/swiftparcel-courier"), (5, "healthy-app"),
    (6, "examples/slack-alerts"), (6, "crash-on-payment"),
    (10.2, "examples/google-calendar"), (13.5, "examples/github-issues"),
), kill="08-slack-alerts", outage=(10, 12))


class Supervisor:
    def __init__(self, plan, directory, *, minute=60, retry_base=60, heartbeat=60, restart_delay=5,
                 provider="offline"):
        self.plan, self.directory, self.minute = plan, directory, minute
        self.retry_base, self.heartbeat, self.restart_delay = retry_base, heartbeat, restart_delay
        self.provider = provider
        self.waiting = plan.cases()
        self.faults = directory / "faults"
        self.faults.mkdir(parents=True)
        self.outage = "planned"
        self.kill_due = True
        self.worker = None
        self.restart_at, self.delay, self.started_worker = 0, restart_delay, 0
        self.report_due = 0
        self.details = {
            "name": plan.name, "provider": provider, "pid": os.getpid(), "started_at": timestamp(), "minutes": plan.minutes,
            "required_minutes": plan.required_minutes, "minute_seconds": minute,
            "max_heartbeat_gap_seconds": 5 * heartbeat, "kill": plan.kill, "cases": dict(self.waiting),
        }
        atomic_write(directory / "plan.json", (json.dumps(self.details, indent=2) + "\n").encode("utf-8"))

    def log(self, entry):
        """Closing the terminal must not end the run, so losing stdout is not an error."""
        try:
            print(json.dumps(entry), flush=True)
        except OSError:
            pass

    def start_worker(self):
        # An executable placed in the faults directory hides the real one, which is how the outage works.
        env = {key: value for key, value in os.environ.items() if not key.startswith("SAMARITAN_")}
        env["PATH"] = f"{self.faults}{os.pathsep}{os.environ['PATH']}"
        with (self.directory / "worker.log").open("ab") as log:
            self.worker = subprocess.Popen(
                [sys.executable, "-m", "repair", "queue", "--evidence", str(self.directory), "work",
                 "--retry-base", str(self.retry_base), "--heartbeat", str(self.heartbeat),
                 "--provider", self.provider],
                cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
            )
        self.started_worker = time.time()

    def add_cases(self, queue, elapsed):
        for case_id, case in list(self.waiting.items()):
            if elapsed >= case["minute"]:
                self.log(queue.enqueue(case_id, scenario=case["scenario"],
                                       requires_approval=case["requires_approval"]))
                del self.waiting[case_id]

    def run_outage(self, queue, elapsed):
        start, end = self.plan.outage
        shim = self.faults / "omega"
        if self.outage == "planned" and elapsed >= start:
            shim.write_text("#!/bin/sh\nexit 1\n")
            shim.chmod(0o700)
            self.outage = "active"
            self.log(queue.record("planned_fault", fault="omega_outage_started"))
        elif self.outage == "active" and elapsed >= end:
            shim.unlink()
            self.outage = "over"
            self.log(queue.record("planned_fault", fault="omega_outage_ended"))

    def kill_worker_mid_repair(self, queue):
        """Wait for the target's investigation checkpoint: Tirion is then working and nothing is saved yet."""
        if not self.kill_due or self.plan.kill in self.waiting or self.worker.poll() is not None:
            return
        row = next(row for row in queue.cases() if row["case_id"] == self.plan.kill)
        if row["status"] == "running" and list(Case(self.directory, self.plan.kill).state()["completed"]) == [
                "baseline", "investigation"]:
            os.kill(self.worker.pid, signal.SIGKILL)
            self.worker.wait()
            self.kill_due = False
            self.log(queue.record("planned_fault", fault="worker_killed", target=self.plan.kill, pid=self.worker.pid))

    def keep_worker_running(self, queue):
        if self.worker.poll() is None:
            return
        now = time.time()
        if not self.restart_at:
            quick = now - self.started_worker < 60
            self.delay = min(self.delay * 2, MAX_RESTART_DELAY) if quick else self.restart_delay
            self.restart_at = now + self.delay
        elif now >= self.restart_at:
            exit_code, self.restart_at = self.worker.returncode, 0
            self.start_worker()
            self.log(queue.record("worker_restarted", exit_code=exit_code, pid=self.worker.pid))

    def write_report(self, queue):
        text, passed = run_report(queue, self.details)
        atomic_write(self.directory / REPORT_FILE, text.encode("utf-8"))
        try:
            atomic_write(self.directory / PAGE_FILE, render_page(queue, self.details).encode("utf-8"))
        except Exception as exc:  # a page that cannot be drawn must never end the run
            self.log({"at": timestamp(), "event": "page_failed", "reason": repr(exc)[:500]})
        self.report_due = time.time() + 60
        return passed

    def write_digest(self, queue):
        """Save the email about the finished run, and send it if an address was given. Never changes the verdict."""
        event = {"event": "digest_written", "path": str(self.directory / DIGEST_FILE)}
        try:
            message = compose(queue, self.details)
            atomic_write(self.directory / DIGEST_FILE, bytes(message))
            if wanted():
                send(message)
                event["event"] = "digest_sent"
        except Exception as exc:  # the reason can hold an address, and logs get shared
            event = {"event": "digest_failed", "reason": exc.__class__.__name__}
        self.log({"at": timestamp(), **event})

    def tick(self, queue, elapsed):
        self.run_outage(queue, elapsed)
        self.add_cases(queue, elapsed)
        self.kill_worker_mid_repair(queue)
        self.keep_worker_running(queue)
        if time.time() >= self.report_due:
            self.write_report(queue)

    def stop_worker(self, queue):
        if self.worker.poll() is None:
            self.worker.terminate()
            try:
                self.worker.wait(STOP_GRACE)
            except subprocess.TimeoutExpired:
                self.worker.kill()
                self.worker.wait()
                self.log(queue.record("worker_stop_forced", pid=self.worker.pid))

    def run(self, stop):
        # Wall-clock time, because the monotonic clock pauses while a Mac sleeps.
        started = time.time()
        with Queue.open(self.directory) as queue:
            self.log(queue.record("run_started", plan=self.plan.name))
            self.start_worker()
            try:
                while not stop.is_set():
                    elapsed = (time.time() - started) / self.minute
                    if elapsed >= self.plan.minutes:
                        break
                    try:
                        self.tick(queue, elapsed)
                    except Exception as exc:  # Supervision has to outlive its own surprises.
                        self.log({"at": timestamp(), "event": "supervisor_error", "error": repr(exc)})
                    stop.wait(min(1, self.minute / 10))
            finally:
                self.stop_worker(queue)
                self.log(queue.record("run_finished", early=stop.is_set()))
                passed = self.write_report(queue)
            self.log({"at": timestamp(), "event": "run_report", "passed": passed,
                      "path": str(self.directory / REPORT_FILE)})
            self.write_digest(queue)
            return passed


def detach(output):
    """Go on in a process that no terminal owns. Returns True there, and False in the process that was started.

    `nohup` is not enough: an app that closes its terminal can kill every descendant of the shell, as the Claude
    app does when it updates itself. So the run gets its own session, and its parent exits.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    child = os.fork()
    if child:
        os.waitpid(child, 0)
        return False
    os.setsid()
    if os.fork():
        os._exit(0)
    with open(os.devnull, "rb") as nothing, output.open("ab") as log:
        os.dup2(nothing.fileno(), 0)
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
    return True


def is_running():
    """The run holds its lock until it exits, however it dies."""
    try:
        with (HOME / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except FileNotFoundError:
        pass
    return False


def output_of(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def stripe_problem():
    """Prove the key, its permissions and the API version work, using the verifier's own known fixtures."""
    try:
        process = subprocess.run(
            [sys.executable, "-m", "verifier", "--provider", "stripe", "--fixture", "both"], cwd=ROOT,
            env={"STRIPE_SECRET_KEY": os.environ.get("STRIPE_SECRET_KEY", "")}, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=240)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"The Stripe sandbox check could not run: {exc.__class__.__name__}."
    return None if process.returncode == 0 else f"The Stripe sandbox check failed: {blocked_reason(process)}"


def preflight(plan, *, allow_battery=False):
    """Return what would ruin the run, and what only might."""
    problems = [f"{tool} is not on PATH." for tool in ("omega", "node", "tirion") if shutil.which(tool) is None]
    warnings = []
    if "Battery Power" in output_of("pmset", "-g", "batt"):
        long_run = plan.minutes > 60 and not allow_battery
        (problems if long_run else warnings).append("This Mac is running on battery. Plug it in.")
    updates = output_of("defaults", "read", "/Library/Preferences/com.apple.SoftwareUpdate",
                        "AutomaticallyInstallMacOSUpdates")
    if updates.strip() == "1":
        warnings.append("Automatic macOS updates are on. A restart would end the run.")
    warnings.append("Keep the lid open. Idle sleep is blocked, but closing the lid still puts the Mac to sleep.")
    return problems, warnings


def announce(directory):
    """Tell the person at the terminal whether the detached run came up."""
    deadline = time.time() + 15
    while time.time() < deadline and not (directory / REPORT_FILE).is_file():
        time.sleep(0.2)
    if not (directory / REPORT_FILE).is_file():
        print(f"The run did not come up. See {directory / 'supervisor.log'}", file=sys.stderr)
        return 2
    print("Started. It no longer needs this terminal, so you can close it.\n"
          "Check on it with: python3 -m repair unattended --status\n"
          f"Evidence: {directory}")
    return 0


def write_recorded(directory, *, digest=False, deliver=False):
    """Make the page or the email digest of a run that was recorded earlier, and send the digest if asked to."""
    if not (directory / "plan.json").is_file() or not (directory / QUEUE_DB).is_file():
        print(f"{directory} is not the directory of an unattended run.", file=sys.stderr)
        return 2
    problem = mail_problem() if deliver else None
    if problem:
        print(f"Not sent. {problem}", file=sys.stderr)
        return 2
    running = directory == (HOME / "latest").resolve() and is_running()
    details = json.loads((directory / "plan.json").read_text(encoding="utf-8"))
    path = directory / (DIGEST_FILE if digest else PAGE_FILE)
    with Queue.open(directory) as queue:
        message = compose(queue, details, running=running) if digest else None
        atomic_write(path, bytes(message) if digest else render_page(queue, details, running=running).encode("utf-8"))
    print(path)
    if deliver:
        try:
            send(message, waits=(0,))
        except OSError as exc:
            print(f"Not sent: {exc.__class__.__name__}.", file=sys.stderr)
            return 2
        print("Sent.")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(prog="python3 -m repair unattended", description=__doc__.splitlines()[0])
    length = parser.add_mutually_exclusive_group()
    length.add_argument("--rehearsal", action="store_true", help="Run the same faults in 20 minutes, not 6.5 hours.")
    length.add_argument("--mixed", action="store_true", help="A 20-minute rehearsal that also repairs apps for the "
                        "example APIs.")
    parser.add_argument("--allow-battery", action="store_true", help="Start the long run without mains power.")
    parser.add_argument("--provider", choices=PROVIDERS, default="offline",
                        help="Judge repairs with simulated payments or Stripe's sandbox.")
    parser.add_argument("--status", action="store_true", help="Print the report of the latest run and exit.")
    parser.add_argument("--page", type=Path, nargs="?", const=HOME / "latest", metavar="RUN",
                        help=f"Write {PAGE_FILE} for a recorded run, by default the latest, and exit.")
    parser.add_argument("--digest", type=Path, nargs="?", const=HOME / "latest", metavar="RUN",
                        help=f"Write {DIGEST_FILE}, the email about a recorded run, by default the latest, and exit.")
    parser.add_argument("--send", action="store_true", help="With --digest: also send it to SAMARITAN_EMAIL_TO.")
    parser.add_argument("--stop", action="store_true", help="End the current run early; it still writes its report.")
    args = parser.parse_args(argv)
    latest = HOME / "latest"
    if args.send and not args.digest:
        parser.error("--send goes with --digest.")
    if args.page or args.digest:
        return write_recorded((args.digest or args.page).resolve(), digest=bool(args.digest), deliver=args.send)
    if args.status or args.stop:
        if not (latest / "plan.json").is_file():
            print("No unattended run has been started.", file=sys.stderr)
            return 2
        details, running = json.loads((latest / "plan.json").read_text(encoding="utf-8")), is_running()
        if args.stop:
            if not running:
                print("No unattended run is in progress.", file=sys.stderr)
                return 2
            os.kill(details["pid"], signal.SIGTERM)
            print("Stopping after the current case. --status shows when it has finished.")
            return 0
        with Queue.open(latest.resolve()) as queue:
            text, _ = run_report(queue, details, running=running)
        print(text, end="")
        return 0
    plan = MIXED if args.mixed else REHEARSAL if args.rehearsal else FULL
    problems, warnings = preflight(plan, allow_battery=args.allow_battery)
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    if not problems and args.provider == "stripe":
        print("Checking the Stripe sandbox...", file=sys.stderr, flush=True)
        problem = stripe_problem()
        problems += [problem] if problem else []
    if not problems and wanted():
        problem = mail_problem()
        problems += [problem] if problem else []
    if problems:
        print("Not started. " + " ".join(problems), file=sys.stderr)
        return 2
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (HOME / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("An unattended run is already in progress.", file=sys.stderr)
            return 2
        directory = HOME / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{plan.name}-{args.provider}"
        directory.mkdir(mode=0o700)
        latest.unlink(missing_ok=True)
        latest.symlink_to(directory.name)
        if not detach(directory / "supervisor.log"):
            return announce(directory)
        if shutil.which("caffeinate"):
            subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
        stop = Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda _signum, _frame: stop.set())
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        try:
            return 0 if Supervisor(plan, directory, provider=args.provider).run(stop) else 1
        except (Blocked, OSError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
