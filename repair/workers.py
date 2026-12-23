"""Bounded CLI calls for the investigator, repair worker, and proof agent."""

import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .state import Blocked, Retryable


ROOT = Path(__file__).resolve().parents[1]

@contextmanager
def worker_call(executable):
    try:
        yield
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Retryable(f"Could not run {executable}: {exc.__class__.__name__}.") from None


def run_child(command, **options):
    """Run in a separate session, so a terminal Ctrl-C reaches the orchestrator but not its child."""
    return subprocess.run(command, capture_output=True, start_new_session=True, **options)


def worker_env():
    """What agents may see: neither the Stripe key nor the mail password."""
    return {key: value for key, value in os.environ.items() if not key.startswith(("STRIPE_", "SAMARITAN_"))}


def omega(case, role, *, prompt=None, candidate=None, receipt=None, project=None):
    launcher = shutil.which("omega")
    if launcher is None:
        raise Retryable("The installed Omega CLI is not on PATH.")
    request = {"role": role, "installation": str(Path(launcher).resolve().parent)}
    if role == "investigator":
        request["input"] = prompt
    elif role == "verifier":
        request.update(python=sys.executable, candidate=str(candidate), receipt=str(receipt),
                       project=str(project) if project else None)
    else:
        raise Blocked("Unknown Omega worker role.")
    env = worker_env()
    env.pop("OPENAI_API_KEY", None)
    env["OMEGA_NO_LIVING_LEARNING"] = "1"
    with TemporaryDirectory(prefix=f"samaritan-omega-{role}-") as work, worker_call("Omega"):
        process = run_child(
            ["node", str(ROOT / "repair/omega-proof.mjs")], cwd=work, env=env,
            input=json.dumps(request), encoding="utf-8", timeout=150,
        )
    case.text(f"omega-{role}.jsonl", process.stdout)
    case.text(f"omega-{role}.stderr.log", process.stderr)
    try:
        events = [json.loads(line) for line in process.stdout.splitlines() if line.strip()]
    except ValueError:
        events = []
    start = next((event for event in events if event.get("type") == "run.started"), {})
    finish = next((event for event in reversed(events) if event.get("type") == "run.finished"), {})
    if process.returncode != 0 or finish.get("status") != "completed" or not start.get("run_id"):
        error = finish.get("error") or f"see omega-{role}.stderr.log"
        raise Retryable(f"Omega {role} exited {process.returncode}: {error}")
    return start["run_id"], finish.get("output", "")


def repair_with_tirion(case, directory):
    with worker_call("Tirion"):
        process = run_child(
            ["tirion", "--mode", "build", "--access", "workspace", "--shell-sandbox", "required",
             "--ephemeral", "--no-subagents", "--no-memory-auto-save", "--allow-tool", "read_slice",
             "--allow-tool", "apply_patch", "--allow-tool", "grep", "--allow-tool", "glob",
             "--max-model-requests", "12", "--prompt-permission-mode", "fail-on-ask",
             "--format", "result-json", "--timeout", "240", "--prompt", "@repair-brief.md"],
            cwd=directory, env=worker_env(), stdin=subprocess.DEVNULL, text=True, timeout=270,
        )
    case.text("tirion.result.json", process.stdout)
    case.text("tirion.stderr.log", process.stderr)
    try:
        result = json.loads(process.stdout)
    except ValueError:
        result = {}
    if process.returncode != 0 or result.get("exit_code") != 0 or not result.get("model_steps"):
        error = result.get("error") or "see tirion.stderr.log"
        raise Retryable(f"Tirion exited {process.returncode}: {error}")
    return {"model_steps": result["model_steps"], "tool_calls": result.get("tools", {}).get("calls")}
