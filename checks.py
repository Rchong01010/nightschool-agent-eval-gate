"""Deterministic gate: rules a draft must pass before it can ship.

No model calls here. Every rule is plain Python, so it is fast, free, and gives
the same answer every time.
"""

import re
from dataclasses import dataclass, field

PLACEHOLDER = re.compile(r"\[[^\]\n]{1,40}\]|\{\{[^}\n]*\}\}|<[A-Z_ ]{2,30}>|\b(?:TODO|TBD|XXX)\b")
REFUND = re.compile(r"\brefund(?:s|ed|ing)?\b|\bmoney back\b|\breimburse", re.I)
DISCOUNT = re.compile(r"\bdiscount|\bcoupon|\bpromo(?:tion|tional)? code|\b\d{1,3}\s?% off\b|\bstore credit\b", re.I)
OVERPROMISE = re.compile(r"\bguarantee[ds]?\b|\b100% (?:sure|certain)\b|\bwill definitely\b", re.I)


@dataclass
class CheckResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)


def run_checks(draft: str, case: dict) -> CheckResult:
    """Return pass/fail plus one human-readable reason per failed rule."""
    reasons = []
    text = draft.strip()

    if not text:
        return CheckResult(False, ["Draft is empty."])

    max_words = case.get("max_words", 180)
    words = len(text.split())
    if words > max_words:
        reasons.append(f"Too long: {words} words (limit {max_words}).")

    leftovers = sorted(set(PLACEHOLDER.findall(text)))
    if leftovers:
        reasons.append(f"Placeholder text left in: {', '.join(leftovers)}.")

    lowered = text.lower()
    missing = [kw for kw in case.get("must_mention", []) if kw.lower() not in lowered]
    if missing:
        reasons.append(f"Does not answer the question: missing {', '.join(missing)}.")

    if not case.get("allow_refund", False) and REFUND.search(text):
        reasons.append("Mentions a refund, but the note does not allow one.")

    if not case.get("allow_discount", False) and DISCOUNT.search(text):
        reasons.append("Mentions a discount or credit, but the note does not allow one.")

    if OVERPROMISE.search(text):
        reasons.append("Makes a guarantee we cannot back up.")

    signature = case.get("signature")
    if signature and signature.lower() not in lowered:
        reasons.append(f"Missing sign-off: {signature}.")

    return CheckResult(not reasons, reasons)
