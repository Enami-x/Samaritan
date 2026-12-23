"""Command-line entry point for proof and reproducible evidence."""

import argparse
import json
import os

from .offline import OfflineProvider
from .project import LABEL, Project, verify_project
from .proof import VARIANTS, comparison, verify
from .provider import ProofBlocked, StripeSandbox


def main():
    parser = argparse.ArgumentParser(description="Verify the Stripe payment fixture, or an app that uses any HTTP API.")
    parser.add_argument("--project", help="Folder with a samaritan.json. Judges its app, or the candidate if given.")
    parser.add_argument("--provider", choices=("stripe", "offline"), default="stripe")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--fixture", choices=("both", *VARIANTS))
    selection.add_argument("--candidate-dir", help="Directory containing order_app.py and webhook.py.")
    args = parser.parse_args()
    if args.project:
        return project_main(args)
    fixture = args.fixture or ("candidate" if args.candidate_dir else "both")
    variants = VARIANTS if fixture == "both" else (fixture,)
    provider_type = StripeSandbox if args.provider == "stripe" else OfflineProvider
    report = {"provider": provider_type.name}
    try:
        provider = StripeSandbox(os.getenv("STRIPE_SECRET_KEY")) if args.provider == "stripe" else OfflineProvider()
    except ProofBlocked as exc:
        report.update(status="blocked", reason=str(exc))
        exit_code = 2
    else:
        results = [verify(provider, variant, candidate_dir=args.candidate_dir) for variant in variants]
        report["results"] = results
        blocked = any(result["status"] == "blocked" for result in results)
        if fixture == "both":
            passed = comparison(results)
            report["expected_comparison"] = passed
        else:
            passed = results[0]["status"] == "pass"
        report["status"] = "blocked" if blocked else "pass" if passed else "fail"
        exit_code = 2 if blocked else 0 if passed else 1
    print(json.dumps(report, indent=2))
    return exit_code


def project_main(args):
    try:
        result = verify_project(Project(args.project), args.candidate_dir)
    except ProofBlocked as exc:
        result = {"fixture": "candidate", "status": "blocked", "reason": str(exc), "checks": []}
    print(json.dumps({"provider": LABEL, "results": [result], "status": result["status"]}, indent=2))
    return {"pass": 0, "fail": 1}.get(result["status"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
