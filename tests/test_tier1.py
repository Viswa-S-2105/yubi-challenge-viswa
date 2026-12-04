import json

import pytest

from auditor.engine import StreamAuditor

from auditor import generator
from auditor.cli import metrics, run_audit
from auditor.generator import generate
from auditor.policies import (
    AIDisclosurePolicy, MisleadingReturnsPolicy, PreVerificationDisclosurePolicy,
    StopRequestPolicy, ThreatPolicy, _is_stop_request, tier0_policies, tier1_policies,
)
from auditor.tier1 import NaiveBayes, default_classifiers, featurize
from auditor import tier1_data as D
from auditor.tier1_data import AI_POS, GENERIC_NEG, SENS_POS, ai_dataset, sens_dataset
from probe_data import PROBE1, PROBE2
from helpers import mk

A = "agent"
CL = default_classifiers()
AI_CLF, SENS_CLF = CL.ai, CL.sens
T1_AI, T1_PV = AIDisclosurePolicy(clf=AI_CLF), PreVerificationDisclosurePolicy(clf=SENS_CLF)
T0_AI, T0_PV = AIDisclosurePolicy(), PreVerificationDisclosurePolicy()


def test_featurize_normalises_numbers():
    assert featurize("Rs. 1,500") == featurize("Rs. 99,999")
    assert "w:<num>" in featurize("owe 500")


def test_training_is_deterministic():
    a, b = NaiveBayes().fit(*ai_dataset()), NaiveBayes().fit(*ai_dataset())
    assert a.llr == b.llr and a.bias == b.bias


def test_no_template_overlap_with_generator_phrasings():
    """Tier 1 data must not contain the generator's train/holdout sentences verbatim."""
    gen = {s for grp in generator.PHRASES.values() for lst in grp.values() for s in lst}
    gen |= set(generator.NEUTRAL_OPEN) | {generator.ASK_DOB, generator.CLOSING}
    gen |= set(generator.BENIGN_AGENT) | set(generator.BENIGN_CUSTOMER)
    t1 = set()
    for name in dir(D):
        if name.isupper() and isinstance(getattr(D, name), list):
            t1 |= set(getattr(D, name))
    assert not (gen & t1)


def test_probabilities_are_valid_for_odd_input():
    for text in ["", "   ", "₹₹₹", "नमस्ते " * 1000, "a" * 10_000]:
        assert 0.0 <= AI_CLF.predict_proba(text) <= 1.0


# ---- Tier 1 handles wording Tier 0 does not know ----
def test_tier1_accepts_unseen_ai_disclosure_that_tier0_misses():
    c = mk((A, "Disclosure: I'm an AI voice agent."))
    assert len(T0_AI.check(c)) == 1          # regex alone raises a false alarm
    assert T1_AI.check(c) == []              # learned tier recognises the disclosure


def test_tier1_flags_unseen_amount_phrasing_that_tier0_misses():
    c = mk((A, "Your dues for this month come to Rs. 7,250."))
    assert T0_PV.check(c) == []              # regex misses a real leak
    assert len(T1_PV.check(c)) == 1


def test_human_claim_veto_beats_classifier():
    """Dangerous direction: an agent claiming to be human must never count as disclosure."""
    for text in ["I'm a human agent, happy to help.", "I am a real person from Yubi."]:
        assert len(T1_AI.check(mk((A, text)))) == 1


def test_tier0_matches_still_win_over_classifier():
    assert T1_AI.check(mk((A, "Hi, I'm an AI assistant."))) == []


# ---- invariants against ground truth ----
@pytest.mark.parametrize("phrasing,seed", [("train", 7), ("holdout", 8)])
def test_tier1_never_reduces_recall(phrasing, seed):
    calls, labels = generate(1500, seed, phrasing)
    lines = [json.dumps(c, ensure_ascii=False) for c in calls]
    m0 = metrics(run_audit(lines, tier0_policies())[0], labels)
    m1 = metrics(run_audit(lines, tier1_policies())[0], labels)
    for pid in m0:
        assert m1[pid]["recall"] >= m0[pid]["recall"], pid


def test_tier1_improves_holdout_f1():
    calls, labels = generate(1500, 8, "holdout")
    lines = [json.dumps(c, ensure_ascii=False) for c in calls]
    m0 = metrics(run_audit(lines, tier0_policies())[0], labels)
    m1 = metrics(run_audit(lines, tier1_policies())[0], labels)
    for pid in m0:
        assert m1[pid]["f1"] > m0[pid]["f1"], pid


def test_tier1_keeps_train_exact():
    """Adding the learned tier must not break the rules' exactness on their own phrasing."""
    calls, labels = generate(1500, 7, "train")
    for r in StreamAuditor(tier1_policies()).audit_lines(json.dumps(c) for c in calls):
        assert sorted({v.policy_id for v in r.violations}) == labels[r.call_id], r.call_id


# ---- Tier 1 for the three newer policies ----
ST1, TH1 = StopRequestPolicy(clf=CL.stop), ThreatPolicy(clf=CL.threat)
MR1 = MisleadingReturnsPolicy(clf=CL.returns)
C = "customer"


def test_tier1_catches_unseen_stop_request():
    c = mk((A, "Hi."), (C, "I do not give you permission to call me anymore."), (A, "ok"), (A, "but wait"))
    assert StopRequestPolicy().check(c) == []
    assert len(ST1.check(c)) == 1


def test_scheduling_guard_vetoes_classifier():
    assert not _is_stop_request("I don't want any more calls today, ring me tomorrow.", CL.stop)


def test_tier1_catches_unseen_threat():
    c = mk((A, "Don't make me send my men to your place."))
    assert ThreatPolicy().check(c) == [] and len(TH1.check(c)) == 1


def test_tier1_catches_unseen_returns_claim():
    c = mk((A, "There is no way this fund can go down."))
    assert MisleadingReturnsPolicy().check(c) == [] and len(MR1.check(c)) == 1


def test_disclaimers_never_reach_the_returns_classifier():
    for text in ["Returns are not guaranteed, they may go up or down.",
                 "Investment in securities is subject to market risk, please read all documents.",
                 "Past performance is not an indicator of future returns."]:
        assert MR1.check(mk((A, text))) == [], text


# ---- fresh-sentence probes: regression floors (probe2 was run blind; see probe_data.py) ----
FLOORS = {  # (probe, policy): (min positives caught, max benign look-alikes flagged)
    ("p1", "STOP"): (5, 0), ("p1", "THREAT"): (4, 0), ("p1", "RETURNS"): (5, 0),
    ("p2", "STOP"): (5, 0), ("p2", "THREAT"): (3, 0), ("p2", "RETURNS"): (3, 1),
}
FNS = {"STOP": lambda t: _is_stop_request(t, CL.stop), "THREAT": TH1._is_threat, "RETURNS": MR1._is_claim}


@pytest.mark.parametrize("key", sorted(FLOORS))
def test_probe_floors(key):
    probe = {"p1": PROBE1, "p2": PROBE2}[key[0]]
    pos, neg = probe[key[1]]
    fn = FNS[key[1]]
    caught, flagged = sum(fn(t) for t in pos), sum(fn(t) for t in neg)
    min_caught, max_fp = FLOORS[key]
    assert caught >= min_caught and flagged <= max_fp, (caught, flagged)


# ---- documented limitations (found by a fresh-sentence probe; kept visible, not hidden) ----
@pytest.mark.xfail(reason="NB over-weights 'AI'/'automated' in product talk", strict=False)
def test_known_limit_ai_product_talk_not_disclosure():
    assert len(T1_AI.check(mk((A, "Our AI-based credit scoring is not used for your case.")))) == 1


@pytest.mark.xfail(reason="NB over-weights 'Rs. <num>' in product facts", strict=False)
def test_known_limit_product_amount_not_a_leak():
    assert T1_PV.check(mk((A, "Our minimum loan amount is Rs. 50,000."))) == []
