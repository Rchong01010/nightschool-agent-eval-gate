"""CLI: draft a reply, gate it, revise once if needed, and print the record.

    python run.py samples/late_order.json
"""

import argparse
import json
import os
import sys
from dataclasses import asdict

from agent import draft_reply
from checks import run_checks
from review import review_draft

MAX_ATTEMPTS = 2  # first draft + one revision


def run(case: dict) -> dict:
    attempts = []
    draft, feedback = None, None
    for number in range(1, MAX_ATTEMPTS + 1):
        draft = draft_reply(case, previous=draft, feedback=feedback)
        checks = run_checks(draft, case)
        # Only spend a reviewer call once the cheap, deterministic gate passes.
        verdict = review_draft(draft, case) if checks.passed else None
        attempts.append({
            "attempt": number,
            "draft": draft,
            "checks": asdict(checks),
            "review": asdict(verdict) if verdict else {"decision": "SKIPPED", "reasons": ["Checks failed."]},
        })
        if checks.passed and verdict.decision == "MERGE":
            return {"status": "SHIP", "final": draft, "attempts": attempts}
        feedback = checks.reasons + (verdict.reasons if verdict else [])
    return {"status": "HOLD_FOR_HUMAN", "final": None, "attempts": attempts}


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft a customer reply behind two gates.")
    parser.add_argument("case", help="path to a JSON case file, e.g. samples/late_order.json")
    args = parser.parse_args()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY first (see .env.example).", file=sys.stderr)
        return 2
    with open(args.case, encoding="utf-8") as f:
        case = json.load(f)
    record = run(case)
    print(json.dumps(record, indent=2))
    return 0 if record["status"] == "SHIP" else 1


if __name__ == "__main__":
    sys.exit(main())
