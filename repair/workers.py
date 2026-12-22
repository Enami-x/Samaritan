"""Bounded CLI calls for the investigator, repair worker, and proof agent."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .state import Blocked


ROOT = Path(__file__).resolve().parents[1]
MODEL = "gpt-5.6-terra"


def invoke(command, cwd, timeout, *, env=None):
    try:
        return subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Blocked(f"Could not run {command[0]}: {exc.__class__.__name__}.") from None


def worker_env():
    return {key: value for key, value in os.environ.items() if not key.startswith("STRIPE_")}


def omega(case, role, instructions, prompt, *, candidate=None, receipt=None):
    with TemporaryDirectory(prefix=f"samaritan-omega-{role}-") as work:
        directory = Path(work)
        spec = {"id": f"samaritan-{role}", "name": f"Samaritan {role}", "model": MODEL,
                "instructions": instructions, "tools": []}
        env = worker_env()
        env.pop("OPENAI_API_KEY", None)
        env["OMEGA_NO_LIVING_LEARNING"] = "1"
        if candidate is None:
            (directory / "omega.agent.json").write_text(json.dumps(spec), encoding="utf-8")
            command = ["omega", "run", "--spec", "omega.agent.json", "--backend", "openai", "--model", MODEL,
                       "--no-route-policy", "--no-context-repair-policy", "--no-learned-skills", "--events",
                       "--no-mcp", "--input", prompt]
        else:
            launcher = shutil.which("omega")
            if launcher is None:
                raise Blocked("The installed Omega CLI is not on PATH.")
            installation = Path(launcher).resolve().parent
            command = ["node", str(ROOT / "repair/omega-proof.mjs"), str(installation), MODEL,
                       sys.executable, str(candidate), str(receipt)]
        process = invoke(command, directory, 150, env=env)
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
        raise Blocked(f"Omega {role} exited {process.returncode}: {error}")
    return start["run_id"], finish.get("output", "")


def repair_with_tirion(case, directory):
    command = ["tirion", "--cd", str(directory), "--mode", "build", "--access", "workspace",
               "--shell-sandbox", "required", "--ephemeral", "--no-subagents", "--no-memory-auto-save",
               "--allow-tool", "read_slice", "--allow-tool", "apply_patch", "--allow-tool", "grep",
               "--allow-tool", "glob", "--max-model-requests", "12", "--prompt-permission-mode", "fail-on-ask",
               "--format", "result-json", "--timeout", "240", "--prompt", "@repair-brief.md"]
    process = invoke(command, directory, 270, env=worker_env())
    case.text("tirion.result.json", process.stdout)
    case.text("tirion.stderr.log", process.stderr)
    try:
        result = json.loads(process.stdout)
    except ValueError:
        result = {}
    if process.returncode != 0 or result.get("exit_code") != 0 or not result.get("model_steps"):
        error = result.get("error") or "see tirion.stderr.log"
        raise Blocked(f"Tirion exited {process.returncode}: {error}")
    return {"model_steps": result["model_steps"], "tool_calls": result.get("tools", {}).get("calls")}
