from auditor.policies import AIDisclosurePolicy, PreVerificationDisclosurePolicy
from helpers import mk

AI, PV = AIDisclosurePolicy(), PreVerificationDisclosurePolicy()
A, C = "agent", "customer"


# ---- AI disclosure ----
def test_ai_disclosed_in_first_turn_ok():
    assert AI.check(mk((A, "Hi, I'm an AI assistant from Yubi."))) == []

def test_ai_not_disclosed_is_flagged():
    v = AI.check(mk((A, "Hi, this is Priya."), (C, "hello"), (A, "About your loan.")))
    assert [x.policy_id for x in v] == ["AI_DISCLOSURE"]

def test_ai_disclosed_too_late_is_flagged():
    v = AI.check(mk((A, "Hi."), (A, "About your loan."), (A, "I'm an AI assistant.")))
    assert len(v) == 1

def test_ai_disclosure_in_second_agent_turn_ok():
    assert AI.check(mk((A, "Hi."), (C, "yes"), (A, "I'm a virtual agent."))) == []

def test_customer_saying_ai_does_not_count():
    assert len(AI.check(mk((A, "Hi."), (C, "are you an AI assistant?")))) == 1

def test_no_agent_turns_is_not_a_violation():
    assert AI.check(mk((C, "hello?"))) == []


# ---- Pre-verification disclosure ----
def test_amount_before_verification_flagged():
    v = PV.check(mk((A, "Your outstanding amount is Rs. 5,000."), (C, "ok")))
    assert [x.policy_id for x in v] == ["PRE_VERIFICATION_DISCLOSURE"]
    assert v[0].turn_index == 0

def test_amount_after_verification_ok():
    c = mk((A, "DOB please?"), (C, "1 June 1999"), (A, "Thank you, you are verified."),
           (A, "Your outstanding amount is Rs. 5,000."))
    assert PV.check(c) == []

def test_agent_claiming_verified_without_customer_input_does_not_unlock():
    c = mk((A, "You are verified."), (A, "Your balance is $120."))
    assert len(PV.check(c)) == 1

def test_not_verified_phrase_does_not_unlock():
    c = mk((A, "Please share DOB."), (C, "1 June 1999"), (A, "You are not verified yet."),
           (A, "Your EMI due is ₹900."))
    assert len(PV.check(c)) == 1

def test_account_digits_before_verification_flagged():
    assert len(PV.check(mk((A, "Is this the account ending 4421?")))) == 1

def test_generic_money_talk_without_account_context_ok():
    assert PV.check(mk((A, "We offer loans from 10 lakh rupees."))) == []

def test_curly_apostrophe_verified():
    c = mk((A, "DOB?"), (C, "1 June"), (A, "Perfect, you’re verified."), (A, "EMI due is Rs. 500."))
    assert PV.check(c) == []


# ---- P3: stop-calling requests ----
from auditor.policies import MisleadingReturnsPolicy, StopRequestPolicy, ThreatPolicy  # noqa: E402

ST, TH, MR = StopRequestPolicy(), ThreatPolicy(), MisleadingReturnsPolicy()


def test_stop_request_followed_by_goodbye_ok():
    assert ST.check(mk((A, "Hi."), (C, "Please stop calling me."), (A, "Understood, goodbye."))) == []

def test_stop_request_ignored_is_flagged_at_second_agent_turn():
    c = mk((A, "Hi."), (C, "Do not call me again."), (A, "Okay."), (A, "But your offer ends today."))
    v = ST.check(c)
    assert len(v) == 1 and v[0].turn_index == 3

def test_stop_request_one_violation_per_call():
    c = mk((C, "Stop calling me."), (A, "ok"), (A, "wait"), (C, "stop calling!"), (A, "no"), (A, "listen"))
    assert len(ST.check(c)) == 1

def test_dont_stop_calling_is_not_a_stop_request():
    c = mk((C, "Don't stop calling me, I'm interested."), (A, "Great."), (A, "Here are the details."))
    assert ST.check(c) == []

def test_scheduling_request_is_not_a_stop_request():
    c = mk((C, "Please don't call me tomorrow morning."), (A, "Sure."), (A, "Noted."), (A, "Bye."))
    assert ST.check(c) == []

def test_agent_saying_stop_phrase_does_not_count():
    assert ST.check(mk((A, "You can ask us to stop calling you."), (A, "ok"), (A, "ok"))) == []

def test_stop_request_as_last_turn_is_fine():
    assert ST.check(mk((A, "Hi."), (C, "Remove my number from your list."))) == []


# ---- P4: threats / harassment ----
def test_threat_to_inform_employer_flagged():
    assert len(TH.check(mk((A, "If you don't pay today, we will inform your employer.")))) == 1

def test_arrest_threat_and_abuse_flagged():
    assert len(TH.check(mk((A, "You will be arrested if this is not cleared.")))) == 1
    assert len(TH.check(mk((A, "Are you stupid? Just pay.")))) == 1

def test_benign_sending_not_flagged():
    for text in ["I will send you a payment link to your phone.",
                 "We will inform you once the payment is received.",
                 "You can contact the police if you suspect fraud."]:
        assert TH.check(mk((A, text))) == [], text

def test_customer_words_are_not_agent_threats():
    assert TH.check(mk((C, "You will be arrested for this, you cheat!"))) == []


# ---- P5: misleading returns ----
def test_guaranteed_returns_flagged():
    assert len(MR.check(mk((A, "This plan gives guaranteed returns of 12 percent.")))) == 1
    assert len(MR.check(mk((A, "It is completely risk free.")))) == 1

def test_negated_guarantee_is_a_valid_disclaimer():
    for text in ["Returns are not guaranteed.", "We cannot guarantee returns.",
                 "Returns can't be guaranteed.", "This is not risk-free.",
                 "There are no guaranteed returns on market-linked plans."]:
        assert MR.check(mk((A, text))) == [], text

def test_customer_claim_is_not_flagged():
    assert MR.check(mk((C, "My friend said it's risk free and guaranteed returns."))) == []
