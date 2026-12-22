"""python3 -m repair --case <id> runs or resumes one case."""

import argparse
import json
import sys
from pathlib import Path

from verifier.provider import ProofBlocked

from .state import Blocked, Case
from .workers import ROOT
from .workflow import run_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, help="Case ID; reuse it to resume.")
    parser.add_argument("--wait-after-patch", action="store_true",
                        help="Wait for a signal immediately after saving a new patch checkpoint.")
    parser.add_argument("--worker-dir", type=Path, help="Optional existing empty directory outside this checkout.")
    args = parser.parse_args()
    try:
        case = Case(ROOT / "evidence", args.case)
        with case.locked():
            try:
                return run_case(case, worker_dir=args.worker_dir, wait_after_patch=args.wait_after_patch)
            except (Blocked, ProofBlocked, OSError, json.JSONDecodeError) as exc:
                case.log("blocked", reason=str(exc))
                return 2
    except (Blocked, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
