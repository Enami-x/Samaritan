"""Judge an app that uses any HTTP API, described by a project folder instead of code written for that API.

The folder's `samaritan.json` says how to run the app and lists checks. Each check runs the app against a local
stand-in for the API, which gives the listed replies, then compares what the app did with what it should have done.
"""

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from urllib.parse import parse_qs, unquote, urlsplit

from .checks import check as check_result
from .provider import ProofBlocked


SPEC = "samaritan.json"
LABEL = "api-stand-in"
TIME_LIMIT = 10  # Seconds for one run of the app. Taking longer is app behavior the checks judge.
MAX_BYTES = 2_000_000
RESERVED = "repair-brief.md"
CALL_FIELDS = ("query", "headers", "body")


def fields(value, where, required=(), optional=()):
    """Refuse misspelled fields: a check that silently ignores one could pass without checking anything."""
    if not isinstance(value, dict):
        raise ProofBlocked(f"{where} must be a JSON object.")
    missing, unknown = [name for name in required if name not in value], set(value) - {*required, *optional}
    if missing or unknown:
        raise ProofBlocked(f"{where}: " + " and ".join(
            f"{problem} {', '.join(sorted(names))}" for problem, names in (("missing", missing), ("unknown", unknown))
            if names) + ".")
    return value


def items(value, where):
    if not isinstance(value, list) or not value:
        raise ProofBlocked(f"{where} must be a list with at least one entry.")
    return value


def validate_check(entry, where):
    fields(entry, where, ("check",), ("api", "steps", "calls", "files", "private"))
    judged = "calls" in entry or "files" in entry
    for rule in entry.get("api", []):
        fields(rule, f"{where} api", ("method", "path", "reply"), CALL_FIELDS)
        for reply in items(rule["reply"], f"{where} reply") if isinstance(rule["reply"], list) else [rule["reply"]]:
            fields(reply, f"{where} reply", (), ("status", "headers", "body", "drop"))
    for step in items(entry.get("steps", [{}]), f"{where} steps"):
        fields(step, f"{where} steps", (), ("args", "input", "exit", "output"))
        judged = judged or "exit" in step or "output" in step
    for call in entry.get("calls", []):
        fields(call, f"{where} calls", ("method", "path", "times"), (*CALL_FIELDS, "same", "distinct"))
        for place in (*call.get("same", []), *call.get("distinct", [])):
            if place.split(".")[0] not in CALL_FIELDS or "." not in place:
                raise ProofBlocked(f"{where} calls: {place} must look like headers.Name, query.name or body.name.")
    if not judged:
        raise ProofBlocked(f"{where} does not say what should happen. Add exit, output, calls or files.")


class Project:
    """A customer's app, notes about the API it uses, and checks that say how it should behave."""

    def __init__(self, directory):
        self.path = Path(directory).resolve()
        try:
            spec = json.loads((self.path / SPEC).read_text(encoding="utf-8"))
        except OSError:
            raise ProofBlocked(f"There is no readable {SPEC} in {directory}.") from None
        except ValueError as exc:
            raise ProofBlocked(f"{SPEC} is not valid JSON: {exc}") from None
        fields(spec, SPEC, ("api", "complaint", "reference", "app", "files", "run", "checks"), ("env",))
        self.api, self.complaint, self.run, self.env = spec["api"], spec["complaint"], spec["run"], spec.get("env", {})
        self.reference, self.app = self._inside(spec["reference"]), self._inside(spec["app"])
        self.files, self.checks = tuple(items(spec["files"], "files")), items(spec["checks"], "checks")
        if not self.app.is_dir() or self.app == self.path:
            raise ProofBlocked("app must be a folder inside the project, so the app never contains its own checks.")
        if not self.reference.is_file() or self.app in self.reference.parents:
            raise ProofBlocked("reference must be a file next to the app folder.")
        if not all(isinstance(part, str) for part in items(self.run, "run")):
            raise ProofBlocked("run must be a command as a list of words.")
        for number, entry in enumerate(self.checks, 1):
            validate_check(entry, f"check {number}")
        self.names = tuple(entry["check"] for entry in self.checks)
        self.private = frozenset(entry["check"] for entry in self.checks if entry.get("private"))
        if len(set(self.names)) != len(self.names):
            raise ProofBlocked("Every check needs its own name.")
        everything = self.everything()
        if sum(path.stat().st_size for path in everything) > MAX_BYTES:
            raise ProofBlocked("The project is larger than 2 MB. Leave out dependencies and data.")
        if {RESERVED, self.reference.name} & {path.name for path in self.app.iterdir()}:
            raise ProofBlocked(f"The app must not contain {RESERVED} or {self.reference.name} at its top level.")
        self.sources(self.app)

    def _inside(self, name):
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts:
            raise ProofBlocked(f"{name} must be a path inside the project.")
        return self.path / path

    def everything(self):
        paths = sorted(self.path.rglob("*"))
        if any(path.is_symlink() for path in paths):
            raise ProofBlocked("The project must not contain symbolic links.")
        return [path for path in paths if path.is_file() and "__pycache__" not in path.parts]

    def sources(self, directory):
        """The files a repair may change, as found in the app or in a candidate."""
        paths = []
        for name in self.files:
            relative = PurePosixPath(name)
            path = Path(directory) / relative
            if relative.is_absolute() or ".." in relative.parts or path.is_symlink() or not path.is_file():
                raise ProofBlocked(f"The app has no regular file {name}.")
            paths.append(path.resolve())
        return tuple(paths)


def contains(actual, expected):
    """Whether `actual` has everything in `expected`. Extra object fields are fine; true is not 1."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            name in actual and contains(actual[name], value) for name, value in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(map(contains, actual, expected))
    return actual == expected and isinstance(actual, bool) == isinstance(expected, bool)


def same(actual, expected):
    return contains(actual, expected) and contains(expected, actual)


def call_matches(call, wanted):
    return (call["method"] == wanted["method"].upper() and call["path"] == wanted["path"]
            and contains(call["query"], {name: str(value) for name, value in wanted.get("query", {}).items()})
            and contains(call["headers"], {name.lower(): value for name, value in wanted.get("headers", {}).items()})
            and ("body" not in wanted or contains(call["body"], wanted["body"])))


def parsed(text, form=False):
    if form:
        return {name: values[0] if len(values) == 1 else values
                for name, values in parse_qs(text, keep_blank_values=True).items()}
    try:
        return json.loads(text)
    except ValueError:
        return text


def compare_calls(calls, wanted):
    """Yield what is wrong with values that must be the same, or different, in every matching call."""
    for rule in ("same", "distinct"):
        for place in wanted.get(rule, []):
            part, name = place.split(".", 1)
            values = [call[part].get(name.lower() if part == "headers" else name)
                      if isinstance(call[part], dict) else None for call in calls]
            different = len({json.dumps(value, sort_keys=True) for value in values})
            if None in values:
                yield f"expected {place} in every matching API call, but some had none"
            elif rule == "same" and different > 1:
                yield f"expected the same {place} in every matching API call, got {different} different values"
            elif rule == "distinct" and different < len(values):
                yield f"expected a different {place} in every matching API call, got repeated values"


class StandIn:
    """A local HTTP server that answers for the API and remembers every call it got."""

    def __init__(self):
        self.rules, self.used, self.calls, self.lock = [], {}, [], Lock()
        stand_in = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def answer(self):
                self.close_connection = True
                raw = self.body()
                reply = stand_in.reply(self.command, self.path, dict(self.headers.items()), raw)
                if reply.get("drop"):
                    return
                body = reply.get("body", "")
                data = (body if isinstance(body, str) else json.dumps(body)).encode("utf-8")
                headers = {"Content-Type": "text/plain" if isinstance(body, str) else "application/json",
                           **reply.get("headers", {}), "Content-Length": str(len(data)), "Connection": "close"}
                self.send_response(reply.get("status", 200))
                for name, value in headers.items():
                    self.send_header(name, str(value))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)

            def body(self):
                if "chunked" not in self.headers.get("Transfer-Encoding", "").lower():
                    return self.rfile.read(int(self.headers.get("Content-Length") or 0))
                parts = []
                while True:
                    size = int(self.rfile.readline().split(b";")[0], 16)
                    parts.append(self.rfile.read(size))
                    self.rfile.readline()
                    if not size:
                        return b"".join(parts)

            do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = answer

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self):
        Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()

    def reply(self, method, target, headers, raw):
        parts = urlsplit(target)
        headers = {name.lower(): value for name, value in headers.items()}
        form = "x-www-form-urlencoded" in headers.get("content-type", "")
        call = {"method": method, "path": unquote(parts.path), "query": parsed(parts.query, form=True),
                "headers": headers, "body": parsed(raw.decode("utf-8", "replace"), form)}
        with self.lock:
            number = next((n for n, rule in enumerate(self.rules) if call_matches(call, rule)), None)
            if number is None:
                reply = {"status": 404, "body": {"error": "Not found"}}
            else:
                replies = self.rules[number]["reply"]
                replies = replies if isinstance(replies, list) else [replies]
                turn = self.used.get(number, 0)
                self.used[number] = turn + 1
                reply = replies[min(turn, len(replies) - 1)]  # The last reply repeats.
            self.calls.append({**call, "answered": "dropped" if reply.get("drop") else reply.get("status", 200)})
        return reply


def shorten(value, limit=600):
    text = value if isinstance(value, str) else json.dumps(value)
    return text if len(text) <= limit else text[:limit] + "…"


def filled(value, base):
    """Put the stand-in's address wherever the project says {api}, for example in a link to the next page."""
    return json.loads(json.dumps(value).replace("{api}", base))


def run_app(project, work, env, step):
    """Run the app once. Returns the exit code, or None if it had to be stopped, with its output and last error."""
    command, path = [*project.run, *map(str, step.get("args", []))], os.environ.get("PATH", os.defpath)
    if command[0] in ("python", "python3"):
        program = sys.executable
    else:
        program = str(work / command[0]) if "/" in command[0] else shutil.which(command[0], path=path)
    data = step.get("input", "")
    try:
        if program is None:
            raise FileNotFoundError
        process = subprocess.run(
            [program, *command[1:]], input=data if isinstance(data, str) else json.dumps(data), encoding="utf-8",
            errors="replace", capture_output=True, cwd=work, env={"PATH": path, "HOME": str(work), **env},
            timeout=TIME_LIMIT)
    except subprocess.TimeoutExpired:
        return None, "", f"The app was still running after {TIME_LIMIT} seconds."
    except OSError:
        raise ProofBlocked(f"The app could not be started, because {command[0]} is not available.") from None
    errors = process.stderr.strip().splitlines()
    return process.returncode, process.stdout.strip(), errors[-1] if errors else ""


def run_check(project, entry, sources):
    with TemporaryDirectory(prefix="samaritan-") as temporary, StandIn() as api:
        work = Path(temporary) / "app"
        shutil.copytree(project.app, work)
        for name, source in zip(project.files, sources):
            shutil.copyfile(source, work / name)
        entry, env = filled(entry, api.base), filled(project.env, api.base)
        api.rules = entry.get("api", [])
        problems, error = [], ""
        for number, step in enumerate(entry.get("steps", [{}]), 1):
            code, output, error = run_app(project, work, env, step)
            wanted = step.get("exit", 0)
            if code is None or (code == 0 if wanted == "error" else code != wanted):
                problems.append(f"run {number}: expected exit code {wanted}, got {'none' if code is None else code}")
            if "output" in step and not same(
                    output if isinstance(step["output"], str) else parsed(output), step["output"]):
                problems.append(f"run {number}: expected output {shorten(step['output'])}, got {shorten(output)}")
        for wanted in entry.get("calls", []):
            matching = [call for call in api.calls if call_matches(call, wanted)]
            if len(matching) != wanted["times"]:
                what = {name: value for name, value in wanted.items() if name not in ("times", "same", "distinct")}
                problems.append(f"expected {wanted['times']} API calls matching {shorten(what)}, got {len(matching)}")
            problems += compare_calls(matching, wanted)
        for name, wanted in entry.get("files", {}).items():
            path = work / PurePosixPath(name)
            text = path.read_text(encoding="utf-8", errors="replace").strip() if path.is_file() else None
            if text is None or not same(text if isinstance(wanted, str) else parsed(text), wanted):
                problems.append(f"expected file {name} to be {shorten(wanted)}, got {shorten(text or 'no such file')}")
        observed = {"problems": problems, "calls": [
            {"call": shorten(f"{call['method']} {call['path']}", 200), "query": shorten(call["query"], 200),
             "body": shorten(call["body"], 200), "answered": call["answered"]} for call in api.calls[:12]]}
        if len(api.calls) > 12:
            observed["more_calls"] = len(api.calls) - 12
        if error:
            observed["app_error"] = shorten(error, 300)
        return check_result(entry["check"], not problems, observed)


def verify_project(project, candidate_dir=None):
    """Judge the app as supplied, or with the candidate's versions of the files a repair may change."""
    try:
        sources = project.sources(project.app if candidate_dir is None else candidate_dir)
        with ThreadPoolExecutor(max_workers=4) as pool:
            checks = list(pool.map(lambda entry: run_check(project, entry, sources), project.checks))
    except ProofBlocked as exc:
        return {"fixture": "candidate", "status": "blocked", "reason": str(exc), "checks": []}
    status = "pass" if all(item["passed"] for item in checks) else "fail"
    return {"fixture": "candidate", "status": status, "checks": checks}
