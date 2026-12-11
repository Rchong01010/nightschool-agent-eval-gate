"""Model gate: a separate reviewer grades the draft against a short rubric.

The reviewer runs on a different model tier with its own system prompt, and
never sees the drafting prompt. It returns MERGE or CHANGES with reasons.
"""

import json
from dataclasses import dataclass

from agent import complete

REVIEW_MODEL = "claude-sonnet-5-5"

REVIEW_SYSTEM = """You review customer-support email replies before they are sent.
You did not write the reply. Grade it against this rubric:

1. Accurate: every fact matches the internal note. Nothing invented.
2. Responsive: it answers what the customer actually asked.
3. Allowed: it offers nothing the note does not allow.
4. Tone: warm and professional, not defensive, not grovelling.
5. Clear: a customer can tell what happens next and when.

Return MERGE only if all five hold. Otherwise return CHANGES and give one short,
specific reason per problem, phrased as an instruction the writer can act on.
For MERGE, give one short reason saying why it is ready."""

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["MERGE", "CHANGES"]},
        "reasons": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["decision", "reasons"],
    "additionalProperties": False,
}


@dataclass
class Verdict:
    decision: str  # "MERGE" or "CHANGES"
    reasons: list[str]


def review_draft(draft: str, case: dict) -> Verdict:
    user = (
        f"Customer email:\n{case['customer_email']}\n\n"
        f"Internal note:\n{case['note']}\n\n"
        f"Reply to review:\n{draft}"
    )
    raw = complete(
        REVIEW_MODEL,
        REVIEW_SYSTEM,
        user,
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": VERDICT_SCHEMA}},
    )
    data = json.loads(raw)
    return Verdict(data["decision"], data["reasons"])
