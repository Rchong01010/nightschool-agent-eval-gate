# Nightschool AI: an agent with an eval gate

This is a small Python agent that drafts a reply to a customer email from a short internal note. Before a draft can ship, it has to pass two gates. The first is a set of deterministic checks written in plain Python. The second is a separate reviewer model that grades the draft against a rubric. If either gate rejects the draft, the agent revises it once using the reasons it was given. If the revision still fails, the draft is held for a person. It uses Anthropic's Claude API through the official Python SDK: `claude-opus-5-5` drafts and `claude-sonnet-5-5` reviews.

## How it works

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

## Sample run

**Example.** This output was not produced by a live API call. The container used to build this repo had no API key, so the record below shows the exact shape `run.py` prints, with a representative draft. The pipeline was run end to end against a local stand-in server that returned this draft and a `MERGE` verdict, so the checks result is real output from `checks.py`. Run it yourself with a key to get a live record.

Input (`samples/late_order.json`):

```json
{
  "customer_email": "Hi, I ordered a rain jacket nine days ago and it still hasn't arrived. The tracking page hasn't changed since Monday. Where is my order and when will it get here? I need it for a trip next weekend.",
  "note": "Carrier lost the first parcel at their depot. We shipped a replacement today by express; it should arrive in 2 business days and a new tracking link goes out by email tonight. No refund or discount needed unless they ask to cancel.",
  "must_mention": ["replacement", "2 business days", "tracking"],
  "allow_refund": false,
  "allow_discount": false,
  "max_words": 150,
  "signature": "The Support Team"
}
```

Output (`python run.py samples/late_order.json`):

```json
{
  "status": "SHIP",
  "final": "Hi there,\n\nSorry for the wait. The carrier lost your first parcel, so we sent a replacement by express today. It should arrive in 2 business days, in time for your trip. A new tracking link will reach your inbox tonight.\n\nThe Support Team",
  "attempts": [
    {
      "attempt": 1,
      "draft": "Hi there,\n\nSorry for the wait. ...",
      "checks": { "passed": true, "reasons": [] },
      "review": {
        "decision": "MERGE",
        "reasons": ["Accurate to the note, answers where and when, offers nothing extra, and says what happens next."]
      }
    }
  ]
}
```

When a gate fails, the record keeps every attempt. Here is an example of a first draft that left out the delivery time:

```json
"checks": { "passed": false, "reasons": ["Does not answer the question: missing 2 business days."] },
"review": { "decision": "SKIPPED", "reasons": ["Checks failed."] }
```

The reviewer is skipped when the checks fail, so no model call is spent on a draft that is already known to be wrong. The reasons go back to the agent for its one revision.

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

The full course on building and evaluating agents is at [Nightschool AI](https://nightschoolai.com).

Nightschool AI is independent and not affiliated with Anthropic. Claude is a trademark of Anthropic.

## License

MIT. See [LICENSE](LICENSE).
