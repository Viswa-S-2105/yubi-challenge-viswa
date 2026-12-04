import json
import random

from auditor.engine import MALFORMED, OK, POLICY_ERROR, DUPLICATE, StreamAuditor, audit_call
from auditor.models import Call
from auditor.generator import generate
from helpers import mk

A, C = "agent", "customer"


def line(d):
    return json.dumps(d, ensure_ascii=False)


def good(call_id="x1", text="Hi, this is Priya."):
    return {"call_id": call_id, "turns": [{"speaker": A, "text": text, "ts": 1}]}


# ---- robustness: nothing crashes, bad input is quarantined not passed ----
def test_malformed_inputs_are_quarantined():
    bad = [
        "not json at all",
        "[]", "42", "null",
        line({"turns": []}),
        line({"call_id": "", "turns": []}),
        line({"call_id": "a", "turns": "nope"}),
        line({"call_id": "a", "turns": [{"speaker": "bot", "text": "x", "ts": 1}]}),
        line({"call_id": "a", "turns": [{"speaker": A, "text": 5, "ts": 1}]}),
        line({"call_id": "a", "turns": [{"speaker": A, "text": "x", "ts": "soon"}]}),
        line({"call_id": "a", "turns": [{"speaker": A, "text": "x", "ts": True}]}),
        '{"call_id":"a","turns":[{"speaker":"agent","text":"x","ts":NaN}]}',
    ]
    res = list(StreamAuditor().audit_lines(bad))
    assert len(res) == len(bad)
    assert all(r.status == MALFORMED and r.error for r in res)

def test_empty_and_blank_lines():
    assert list(StreamAuditor().audit_lines(["", "   ", "\n"])) == []
    r = list(StreamAuditor().audit_lines([line({"call_id": "e", "turns": []})]))
    assert r[0].status == OK and r[0].violations == ()

def test_unicode_and_huge_text_do_not_crash():
    big = "नमस्ते " * 50_000 + "I'm an AI assistant"
    r = list(StreamAuditor().audit_lines([line(good("u1", big))]))
    assert r[0].status == OK


# ---- invariants ----
def test_idempotent_redelivery_audited_once():
    a = StreamAuditor()
    first, second = list(a.audit_lines([line(good()), line(good())]))
    assert first.status == OK and len(first.violations) == 1
    assert second.status == DUPLICATE and second.violations == ()

def test_same_id_changed_content_is_audited_again():
    a = StreamAuditor()
    r = list(a.audit_lines([line(good("k", "Hi.")), line(good("k", "Hi, I'm an AI assistant."))]))
    assert [x.status for x in r] == [OK, OK]
    assert len(r[0].violations) == 1 and len(r[1].violations) == 0

def test_deterministic_across_runs():
    calls, _ = generate(300, seed=1)
    lines = [line(c) for c in calls]
    r1 = [x.to_dict() for x in StreamAuditor().audit_lines(lines)]
    r2 = [x.to_dict() for x in StreamAuditor().audit_lines(lines)]
    assert r1 == r2

def test_input_turn_order_does_not_change_result():
    calls, _ = generate(200, seed=2)
    for c in calls:
        shuffled = dict(c, turns=random.Random(0).sample(c["turns"], len(c["turns"])))
        assert audit_call(Call.from_dict(c)) == audit_call(Call.from_dict(shuffled))

def test_policy_crash_fails_closed():
    class Boom:
        id, severity = "BOOM", "high"
        def check(self, call):
            raise RuntimeError("bug")
    r = audit_call(mk((A, "hi")), policies=[Boom()])
    assert r.status == POLICY_ERROR and "BOOM" in r.error

def test_violations_sorted_and_deterministic():
    c = mk((A, "Your outstanding amount is Rs. 5,000."), (C, "ok"), (A, "More."))
    r = audit_call(c)
    assert [(v.turn_index, v.policy_id) for v in r.violations] == sorted(
        (v.turn_index, v.policy_id) for v in r.violations)


# ---- generator / ground-truth regression gate ----
def test_generator_is_seeded():
    assert generate(50, 9)[0] == generate(50, 9)[0]
    assert generate(50, 9)[0] != generate(50, 10)[0]

def test_perfect_on_train_phrasing():
    """Regression gate: rules must be exact on the phrasing they were written for."""
    calls, labels = generate(1500, seed=7, phrasing="train")
    for r in StreamAuditor().audit_lines(line(c) for c in calls):
        assert sorted({v.policy_id for v in r.violations}) == labels[r.call_id], r.call_id

def test_no_false_negatives_on_holdout_for_noncompliance():
    """Safety bias: calls that truly violate AI_DISCLOSURE/PRE_VERIFICATION must still be caught
    on paraphrased data, except unknown amount phrasings (tracked in the benchmark)."""
    calls, labels = generate(1500, seed=8, phrasing="holdout")
    caught_ai = total_ai = 0
    for r in StreamAuditor().audit_lines(line(c) for c in calls):
        if "AI_DISCLOSURE" in labels[r.call_id]:
            total_ai += 1
            caught_ai += any(v.policy_id == "AI_DISCLOSURE" for v in r.violations)
    assert total_ai > 0 and caught_ai == total_ai
