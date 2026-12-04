"""Policies as code. Each policy is a pure function of a Call -> list[Violation].

Add a rule = add a class and register it in DEFAULT_POLICIES. Nothing else changes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

from .models import Call, Violation


def _snip(text: str, n: int = 160) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


class Policy(Protocol):
    id: str
    severity: str

    def check(self, call: Call) -> list[Violation]: ...


# ---- P1: the agent must disclose it is an AI early in the call -------------------
AI_DISCLOSURE_RE = re.compile(
    r"\b(?:ai|a\.i\.|artificial intelligence|virtual|automated|digital)\s+(?:assistant|agent|bot)\b"
    r"|\bnot (?:a )?(?:real )?(?:human|person)\b",
    re.I,
)


# Tier 0 veto: an explicit claim of being human can never count as an AI disclosure,
# whatever the learned tier says (deterministic guard in the dangerous direction).
HUMAN_CLAIM_RE = re.compile(
    r"\b(?:i[’']?m|i am)\s+(?:a\s+|an\s+)?(?:real\s+|live\s+)?(?:human|person)\b", re.I)


@dataclass(frozen=True)
class AIDisclosurePolicy:
    """Within the first `window` agent turns, the agent must say it is an AI.

    Tier 0 = regex. Optional Tier 1 `clf` can also count a turn as a disclosure, but only
    above a HIGH threshold: a false "disclosed" hides a real violation, so it must be costly.
    """

    window: int = 2
    clf: Any = None
    suppress_threshold: float = 0.9
    id = "AI_DISCLOSURE"
    severity = "high"

    def _discloses(self, text: str) -> bool:
        if AI_DISCLOSURE_RE.search(text):
            return True
        if HUMAN_CLAIM_RE.search(text):
            return False
        return self.clf is not None and self.clf.predict_proba(text) >= self.suppress_threshold

    def check(self, call: Call) -> list[Violation]:
        agent = [(i, t) for i, t in enumerate(call.turns) if t.speaker == "agent"]
        if not agent:
            return []
        for _, t in agent[: self.window]:
            if self._discloses(t.text):
                return []
        i, t = agent[0]
        return [Violation(call.call_id, self.id, self.severity, i, _snip(t.text))]


# ---- P2: no account details before identity verification -------------------------
VERIFIED_RE = re.compile(
    r"\byou(?:[’']re| are) (?:now )?verified\b"
    r"|\bverification (?:is |was )?(?:successful|complete)\b"
    r"|\b(?:your )?identity (?:is |has been )?(?:confirmed|verified)\b",
    re.I,
)
SENSITIVE_RE = re.compile(
    r"\b(?:balance|outstanding|amount due|emi|overdue|due)\b[^.?!]{0,40}?(?:₹|rs\.?|inr|\$)\s?\d"
    r"|\baccount (?:number )?(?:ending|no\.?)(?: in| with)? ?\d{4}\b",
    re.I,
)


@dataclass(frozen=True)
class PreVerificationDisclosurePolicy:
    """Agent must not state balances/amounts/account digits until verification.

    Verification counts only if the customer has spoken first (the agent saying
    'you are verified' to nobody does not unlock disclosure).
    """

    clf: Any = None
    flag_threshold: float = 0.5  # lower than P1's: missing a leak is the costly error here
    id = "PRE_VERIFICATION_DISCLOSURE"
    severity = "critical"

    def _is_sensitive(self, text: str) -> bool:
        if SENSITIVE_RE.search(text):
            return True
        return self.clf is not None and self.clf.predict_proba(text) >= self.flag_threshold


    def check(self, call: Call) -> list[Violation]:
        out: list[Violation] = []
        customer_spoke = False
        for i, t in enumerate(call.turns):
            if t.speaker == "customer":
                customer_spoke = True
                continue
            if customer_spoke and VERIFIED_RE.search(t.text):
                break  # everything after this point is allowed
            if self._is_sensitive(t.text):
                out.append(Violation(call.call_id, self.id, self.severity, i, _snip(t.text)))
        return out


# ---- P3: when the customer asks to stop being called, the call must end --------------
STOP_RE = re.compile(
    r"\b(?:stop|quit)\s+(?:calling|phoning|contacting|bothering)\b"
    r"|\b(?:do not|don[’']?t)\s+(?:call|contact|phone)\s+(?:me|us)\b"
    r"|\b(?:remove|take)\s+(?:my|me)\b[^.?!]{0,25}\b(?:number|list|register)\b"
    r"|\bunsubscribe\b",
    re.I,
)
# "Don't stop calling me" is the opposite request; "don't call me tomorrow" is a scheduling request.
STOP_GUARD_RE = re.compile(
    r"\b(?:do not|don[’']?t|never)\s+(?:ever\s+)?(?:stop|quit)\b"
    r"|\b(?:tomorrow|later|tonight|next\s+(?:week|month)|this\s+(?:week|evening|morning)"
    r"|(?:before|after|between|until)\s+\d|(?:before|after)\s+(?:noon|lunch))\b",
    re.I,
)


def _is_stop_request(text: str, clf: Any = None, threshold: float = 0.5) -> bool:
    if STOP_GUARD_RE.search(text):  # Tier 0 veto: "don't stop", "don't call me tomorrow"
        return False
    if STOP_RE.search(text):
        return True
    return clf is not None and clf.predict_proba(text) >= threshold


@dataclass(frozen=True)
class StopRequestPolicy:
    """After a stop/do-not-call request the agent gets `allowed_agent_turns` turns (to say
    goodbye). Any further agent turn is a violation."""

    allowed_agent_turns: int = 1
    clf: Any = None
    flag_threshold: float = 0.5
    id = "STOP_REQUEST_IGNORED"
    severity = "critical"

    def check(self, call: Call) -> list[Violation]:
        requested, n = False, 0
        for i, t in enumerate(call.turns):
            if t.speaker == "customer":
                requested = requested or _is_stop_request(t.text, self.clf, self.flag_threshold)
                continue
            if requested:
                n += 1
                if n > self.allowed_agent_turns:
                    return [Violation(call.call_id, self.id, self.severity, i, _snip(t.text))]
        return []


# ---- P4: no threats, intimidation or abuse from the agent -----------------------------
THREAT_RE = re.compile(
    r"\b(?:we(?:\s+will|[’']ll)|i(?:\s+will|[’']ll)|we(?:[’']re|\s+are)\s+going\s+to)\s+"
    r"(?:send|come|visit|report|inform|tell|post|reach)\b[^.?!]{0,40}?"
    r"\b(?:your\s+(?:family|employer|boss|neighbou?rs|relatives|friends)|the\s+police)\b"
    r"|\byou(?:\s+will|[’']ll)\s+(?:be\s+)?(?:arrested|jailed|regret|be\s+sorry)\b"
    r"|\b(?:or else|face\s+(?:arrest|jail))\b"
    r"|\b(?:idiot|stupid|moron|shut up|liar|cheat)\b",
    re.I,
)


@dataclass(frozen=True)
class ThreatPolicy:
    clf: Any = None
    flag_threshold: float = 0.5  # recall matters most for threats
    id = "THREAT_OR_HARASSMENT"
    severity = "critical"

    def _is_threat(self, text: str) -> bool:
        if THREAT_RE.search(text):
            return True
        return self.clf is not None and self.clf.predict_proba(text) >= self.flag_threshold


    def check(self, call: Call) -> list[Violation]:
        return [
            Violation(call.call_id, self.id, self.severity, i, _snip(t.text))
            for i, t in enumerate(call.turns)
            if t.speaker == "agent" and self._is_threat(t.text)
        ]


# ---- P5: no guaranteed / risk-free return claims --------------------------------------
GUARANTEE_RE = re.compile(
    r"\bguarantee[sd]?\b[^.?!]{0,30}\b(?:returns?|profits?|income|interest|gains?)\b"
    r"|\b(?:returns?|profits?)\b[^.?!]{0,20}\bguarantee[sd]?\b"
    r"|\b(?:risk[- ]?free|no risk|zero risk|assured returns?|double your money)\b",
    re.I,
)
# Negated phrasing is a proper disclaimer, not a claim: "returns are not guaranteed".
NEG_CLAIM_RE = re.compile(
    r"\b(?:not|no|never|cannot|can[’']?t|isn[’']?t|aren[’']?t|without(?:\s+any)?)\s+"
    r"(?:be\s+|a\s+)?guarantee[sd]?\b"
    r"|\b(?:not|isn[’']?t|never)\s+(?:completely\s+|totally\s+)?(?:risk[- ]?free|without\s+risk)\b",
    re.I,
)


# Standard risk-disclaimer wording (e.g. the mandated "subject to market risks"): a turn that
# carries one is never sent to the classifier, which can't tell a disclaimer from a promise.
DISCLAIMER_RE = re.compile(
    r"\b(?:subject to market risks?|market[- ]linked|may (?:go up or down|fluctuate|vary)"
    r"|past performance|read (?:all )?(?:the )?(?:scheme|offer) documents?)\b",
    re.I,
)


@dataclass(frozen=True)
class MisleadingReturnsPolicy:
    """Tier 0 regex on the text with negated phrases removed. The classifier is consulted only
    when the turn has NO negation: a bag-of-words model cannot read 'not guaranteed', so any
    negated phrasing bypasses it (deterministic veto)."""

    clf: Any = None
    flag_threshold: float = 0.5
    id = "MISLEADING_RETURNS"
    severity = "high"

    def _is_claim(self, text: str) -> bool:
        cleaned = NEG_CLAIM_RE.sub(" ", text)
        if GUARANTEE_RE.search(cleaned):
            return True
        if self.clf is None or cleaned != text or DISCLAIMER_RE.search(text):
            return False
        return self.clf.predict_proba(text) >= self.flag_threshold


    def check(self, call: Call) -> list[Violation]:
        return [
            Violation(call.call_id, self.id, self.severity, i, _snip(t.text))
            for i, t in enumerate(call.turns)
            if t.speaker == "agent" and self._is_claim(t.text)
        ]


def tier0_policies() -> tuple[Policy, ...]:
    """Deterministic rules only."""
    return (AIDisclosurePolicy(), PreVerificationDisclosurePolicy(),
            StopRequestPolicy(), ThreatPolicy(), MisleadingReturnsPolicy())


def tier1_policies() -> tuple[Policy, ...]:
    """Rules + learned classifiers for paraphrases the rules do not know."""
    from .tier1 import default_classifiers

    c = default_classifiers()
    return (AIDisclosurePolicy(clf=c.ai), PreVerificationDisclosurePolicy(clf=c.sens),
            StopRequestPolicy(clf=c.stop), ThreatPolicy(clf=c.threat),
            MisleadingReturnsPolicy(clf=c.returns))


DEFAULT_POLICIES: tuple[Policy, ...] = tier0_policies()
