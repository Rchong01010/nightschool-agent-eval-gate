"""The drafting agent: turns a customer email and a short internal note into a reply.

Uses Anthropic's Claude API through the official `anthropic` SDK. The client
reads ANTHROPIC_API_KEY from the environment.
"""

import anthropic

DRAFT_MODEL = "claude-opus-5-5"

# Server-side refusal fallbacks (beta): if the model declines, the API reroutes
# the same request to a suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"

DRAFT_SYSTEM = """You write replies to customer emails for a small online shop.

You get the customer's email and a short internal note from a teammate saying
what is true and what we are allowed to offer. Write the reply the teammate
would send.

Rules:
- Answer the customer's actual question directly, in the first two sentences.
- Use only facts from the note. Do not invent dates, order details or policies.
- Do not mention refunds, discounts, coupons or credits unless the note
  explicitly allows them.
- No placeholders such as [Name] or {{order_id}}. If a detail is unknown, write
  around it.
- Plain text, friendly and short: under {max_words} words. Sign off as
  "{signature}".
Return only the email body, with no subject line and no commentary."""


def complete(model: str, system: str, user: str, **extra) -> str:
    """Send one request and return the text of the reply."""
    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        betas=[FALLBACK_BETA],
        fallbacks="default",
        **extra,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"{model} declined the request")
    return "".join(b.text for b in response.content if b.type == "text").strip()


def draft_reply(case: dict, previous: str | None = None, feedback: list[str] | None = None) -> str:
    """Write a first draft, or revise `previous` using reviewer/check feedback."""
    system = DRAFT_SYSTEM.format(
        max_words=case.get("max_words", 180),
        signature=case.get("signature", "The Support Team"),
    )
    user = f"Customer email:\n{case['customer_email']}\n\nInternal note:\n{case['note']}"
    if previous is not None:
        fixes = "\n".join(f"- {item}" for item in feedback or [])
        user += (
            f"\n\nYour previous draft:\n{previous}\n\n"
            f"It was sent back with these problems:\n{fixes}\n\n"
            "Rewrite the reply so every problem is fixed and the rules still hold."
        )
    return complete(DRAFT_MODEL, system, user, output_config={"effort": "medium"})
