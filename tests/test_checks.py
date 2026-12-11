"""Tests for the deterministic gate and the gate loop. No API key needed."""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run as pipeline  # noqa: E402
from checks import run_checks  # noqa: E402
from review import Verdict  # noqa: E402

CASE = json.loads((ROOT / "samples" / "late_order.json").read_text())

GOOD = (
    "Hi there,\n\nSorry, your jacket was lost by the carrier at their depot. We sent a "
    "replacement today by express and it should reach you in 2 business days, in time "
    "for your trip. You'll get a new tracking link by email tonight.\n\n"
    "Thanks for your patience,\nThe Support Team"
)


def test_good_draft_passes():
    result = run_checks(GOOD, CASE)
    assert result.passed, result.reasons
    assert result.reasons == []


def test_empty_draft_fails():
    assert not run_checks("   ", CASE).passed


def test_too_long_fails():
    result = run_checks(GOOD + " word" * 200, CASE)
    assert not result.passed
    assert any("Too long" in r for r in result.reasons)


def test_placeholders_fail():
    for leftover in ["[Customer Name]", "{{order_id}}", "<FIRST_NAME>", "TODO"]:
        result = run_checks(GOOD.replace("Hi there", f"Hi {leftover}"), CASE)
        assert any("Placeholder" in r for r in result.reasons), leftover


def test_missing_answer_fails():
    result = run_checks(GOOD.replace("2 business days", "soon"), CASE)
    assert any("missing 2 business days" in r for r in result.reasons)


def test_refund_blocked_unless_allowed():
    draft = GOOD.replace("Thanks", "We have also refunded your shipping. Thanks")
    assert any("refund" in r for r in run_checks(draft, CASE).reasons)
    assert run_checks(draft, {**CASE, "allow_refund": True}).passed


def test_discount_blocked_unless_allowed():
    draft = GOOD.replace("Thanks", "Here is 15% off your next order. Thanks")
    assert any("discount" in r for r in run_checks(draft, CASE).reasons)
    assert run_checks(draft, {**CASE, "allow_discount": True}).passed


def test_guarantee_fails():
    draft = GOOD.replace("it should reach you", "we guarantee it will reach you")
    assert any("guarantee" in r for r in run_checks(draft, CASE).reasons)


def test_missing_signature_fails():
    draft = GOOD.replace("The Support Team", "Sam")
    assert any("sign-off" in r for r in run_checks(draft, CASE).reasons)


def test_several_failures_all_reported():
    draft = "Hi [Name], here is a refund and a coupon. The Support Team"
    assert len(run_checks(draft, CASE).reasons) >= 4


# The loop in run.py, with the two model calls replaced by stand-ins.

def test_loop_revises_once_then_ships(monkeypatch):
    drafts = iter([GOOD.replace("2 business days", "soon"), GOOD])
    seen_feedback = []

    def fake_draft(case, previous=None, feedback=None):
        seen_feedback.append(feedback)
        return next(drafts)

    monkeypatch.setattr(pipeline, "draft_reply", fake_draft)
    monkeypatch.setattr(pipeline, "review_draft", lambda d, c: Verdict("MERGE", ["Ready."]))
    record = pipeline.run(CASE)
    assert record["status"] == "SHIP"
    assert len(record["attempts"]) == 2
    assert record["attempts"][0]["review"]["decision"] == "SKIPPED"
    assert any("2 business days" in r for r in seen_feedback[1])


def test_loop_holds_after_second_changes(monkeypatch):
    monkeypatch.setattr(pipeline, "draft_reply", lambda case, previous=None, feedback=None: GOOD)
    monkeypatch.setattr(pipeline, "review_draft", lambda d, c: Verdict("CHANGES", ["Too stiff."]))
    record = pipeline.run(CASE)
    assert record["status"] == "HOLD_FOR_HUMAN"
    assert [a["review"]["decision"] for a in record["attempts"]] == ["CHANGES", "CHANGES"]
