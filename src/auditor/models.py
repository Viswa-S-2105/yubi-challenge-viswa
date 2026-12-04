"""Core data model: strict parsing so bad input is quarantined, never silently passed."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any

SPEAKERS = ("agent", "customer")


class MalformedCall(ValueError):
    """Raised when an input record cannot be turned into a valid Call."""


@dataclass(frozen=True)
class Turn:
    speaker: str
    text: str
    ts: float


@dataclass(frozen=True)
class Call:
    call_id: str
    turns: tuple[Turn, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Any) -> "Call":
        if not isinstance(d, dict):
            raise MalformedCall("record is not a JSON object")
        call_id = d.get("call_id")
        if not isinstance(call_id, str) or not call_id.strip():
            raise MalformedCall("missing or empty call_id")
        raw = d.get("turns")
        if not isinstance(raw, list):
            raise MalformedCall("turns must be a list")
        turns: list[Turn] = []
        for i, t in enumerate(raw):
            if not isinstance(t, dict):
                raise MalformedCall(f"turn {i} is not an object")
            speaker, text, ts = t.get("speaker"), t.get("text"), t.get("ts")
            if speaker not in SPEAKERS:
                raise MalformedCall(f"turn {i} has invalid speaker")
            if not isinstance(text, str):
                raise MalformedCall(f"turn {i} text must be a string")
            if isinstance(ts, bool) or not isinstance(ts, (int, float)) or not math.isfinite(ts):
                raise MalformedCall(f"turn {i} has invalid ts")
            turns.append(Turn(speaker, text, float(ts)))
        turns.sort(key=lambda t: t.ts)  # stable: policies always see chronological order
        meta = d.get("metadata")
        return cls(call_id, tuple(turns), meta if isinstance(meta, dict) else {})

    def fingerprint(self) -> str:
        payload = json.dumps(
            [[t.speaker, t.text, t.ts] for t in self.turns],
            ensure_ascii=False, separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Violation:
    call_id: str
    policy_id: str
    severity: str
    turn_index: int
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
