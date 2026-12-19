# Nightschool AI: an agent with an eval gate

This is a small AI agent that writes replies to customer emails, but it is not allowed to send an answer until two gates pass it: a set of fixed rules written in plain Python, and a second, independent AI reviewer. If either gate says no, the agent gets one try to fix the draft; if it still fails, the draft goes to a person instead of the customer.

## What it catches

The sample case (`samples/late_order.json`): a customer asks where their rain jacket is. The internal note says the carrier lost the parcel, a replacement went out today by express, it should arrive in 2 business days, a new tracking link goes out tonight, and no refund or discount is allowed.

**A bad draft** (written by hand to show the kinds of mistakes the gate stops):

```text
Hi [Customer Name],

So sorry about this! Your jacket is on its way and we guarantee it will arrive before your trip. As an apology, here is 15% off your next order.

The Support Team
```

**Blocked by the rule checks (`checks.py`).** Real output:

```text
bad draft: passed=False
  - Placeholder text left in: [Customer Name].
  - Does not answer the question: missing replacement, 2 business days, tracking.
  - Mentions a discount or credit, but the note does not allow one.
  - Makes a guarantee we cannot back up.
```

**The fixed draft:**

```text
Hi there,

Sorry for the wait. The carrier lost your first parcel, so we sent a replacement by express today. It should reach you in 2 business days, before your trip. A new tracking link will arrive by email tonight.

The Support Team
```

```text
fixed draft: passed=True
```

How this was made: both drafts were written by hand to show the gate, and only the rule checks were run on them. The AI reviewer step was **not** run, and neither was the full `python run.py` loop, because the machine used to build this page had no Anthropic API key. With a key, `python run.py samples/late_order.json` runs the whole loop (draft, checks, reviewer, one revision) and prints every attempt.

<details>
<summary>Run this check yourself from the repo folder (no API key needed)</summary>

```python
import json
from checks import run_checks

case = json.load(open("samples/late_order.json"))
bad = """Hi [Customer Name],

So sorry about this! Your jacket is on its way and we guarantee it will arrive before your trip. As an apology, here is 15% off your next order.

The Support Team"""
result = run_checks(bad, case)
print(result.passed, result.reasons)
```

</details>

## Why not just ask a chatbot?

A chat assistant will happily write the bad draft above, and then you are the only check. Here the rules are written down once, run on every draft, and give the same answer every time; a separate reviewer reads each draft that passes them; and a draft that fails twice never reaches the customer. You can read, change and test every rule.

**What it costs:** the code is free and MIT-licensed. The rule checks and the tests run on your machine with no account. Running the full agent needs your own Anthropic API key, and Anthropic bills those calls to you.

## How it works

Under the hood it uses Anthropic's Claude API through the `anthropic` Python SDK: `claude-opus-5-5` drafts and `claude-sonnet-5-5` reviews.

```
 customer email + internal note
              |
              v
        +-----------+
        |   draft   |  agent.py   (claude-opus-5-5)
        +-----------+
              |
              v
        +-----------+  fail
        |  checks   |---------------------+
        +-----------+  checks.py          |
              | pass   (no model call)    |
              v                           |
        +-----------+  CHANGES            |
        | reviewer  |-------------------->+--> revise once with the reasons
        +-----------+  review.py          |    (then both gates run again;
              | MERGE  (claude-sonnet-5-5)|     a second failure is held
              v                           |     for a person)
            SHIP                          |
```

| File | Role |
|---|---|
| `agent.py` | Drafts the reply, or revises it from the feedback |
| `checks.py` | Deterministic rules: length limit, leftover placeholders, required answer keywords, no refunds or discounts unless the note allows them, no guarantees, sign-off present |
| `review.py` | A separate reviewer with its own system prompt and a different model tier. It returns `MERGE` or `CHANGES` with reasons, as schema-constrained JSON |
| `run.py` | CLI. Runs the loop and prints a JSON record of every attempt with both verdicts |
| `samples/late_order.json` | Sample input: the email, the note, and the rules for this case |
| `tests/test_checks.py` | Tests for the checks and the loop. They run without an API key |

## How to run

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # or copy .env.example to .env and load it
python run.py samples/late_order.json
```

Run the tests (no key needed): `python -m pytest -q`

`run.py` exits with 0 when the draft ships and 1 when it is held for a person, so you can use it in a script or CI step. Both model calls opt in to the API's server-side refusal fallback (beta `server-side-fallback-2026-07-01`, `fallbacks: "default"`). If you don't want that, remove those two arguments in `agent.py`.

## Why two gates

Each gate catches mistakes the other one misses.

- **Deterministic checks catch what a model misses.** A reviewer model can read "15% off your next order" as good service and approve it, even when the note never allowed a discount. It can also skim past a leftover `[Customer Name]`. A regex doesn't get tired or talk itself into anything. Rules like these are free, instant, give the same answer every time, and are easy to test.
- **The reviewer catches what rules miss.** No keyword list can tell a reply that answers the question from one that only mentions the right words. Rules also can't spot an invented fact or a tone that sounds defensive. A second model with a different prompt, which never saw the drafting instructions, is good at exactly these judgment calls.

Running the cheap gate first means the reviewer only sees drafts that already meet the hard rules. Giving the agent a single revision limits the cost, and anything that still fails goes to a person.

## Learn more

Want to build agents like this one? Start with the free AI roadmap: https://nightschoolai.com/ai-roadmap?utm_source=github&utm_medium=referral&utm_campaign=eval-gate-repo

The full course on building and evaluating agents is at [Nightschool AI](https://nightschoolai.com).

Uses Anthropic's Claude API. Nightschool AI is an independent school and is not affiliated with Anthropic. Claude is a trademark of Anthropic.

## License

MIT. See [LICENSE](LICENSE).
