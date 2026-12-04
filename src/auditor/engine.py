"""Audit engine: parse -> dedupe -> run policies. Fails closed, never crashes on bad input."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterable, Iterator, Sequence

from .models import Call, MalformedCall, Violation
from .policies import DEFAULT_POLICIES, Policy

OK, MALFORMED, DUPLICATE, POLICY_ERROR = "ok", "malformed", "duplicate_skipped", "policy_error"


@dataclass(frozen=True)
class AuditResult:
    call_id: str | None
    status: str
    violations: tuple[Violation, ...] = ()
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "status": self.status,
            "violations": [v.to_dict() for v in self.violations],
            "error": self.error,
        }


def audit_call(call: Call, policies: Sequence[Policy] = DEFAULT_POLICIES) -> AuditResult:
    """Pure and deterministic. A crashing policy is surfaced, not swallowed (fail closed)."""
    found: list[Violation] = []
    for p in policies:
        try:
            found.extend(p.check(call))
        except Exception as exc:  # noqa: BLE001 - deliberate: never let a bug read as "clean"
            return AuditResult(call.call_id, POLICY_ERROR, tuple(found), f"{p.id}: {exc!r}")
    found.sort(key=lambda v: (v.turn_index, v.policy_id))
    return AuditResult(call.call_id, OK, tuple(found))


class StreamAuditor:
    """Stateful wrapper adding idempotency. NOTE: `_seen` is in-memory (10x bottleneck;
    production would use a shared store such as Redis or a unique DB constraint)."""

    def __init__(self, policies: Sequence[Policy] = DEFAULT_POLICIES) -> None:
        self.policies = tuple(policies)
        self._seen: set[tuple[str, str]] = set()

    def audit_record(self, record: Any) -> AuditResult:
        try:
            call = Call.from_dict(record)
        except MalformedCall as exc:
            cid = record.get("call_id") if isinstance(record, dict) else None
            return AuditResult(cid if isinstance(cid, str) else None, MALFORMED, error=str(exc))
        key = (call.call_id, call.fingerprint())
        if key in self._seen:
            return AuditResult(call.call_id, DUPLICATE)
        self._seen.add(key)
        return audit_call(call, self.policies)

    def audit_lines(self, lines: Iterable[str]) -> Iterator[AuditResult]:
        for n, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                yield AuditResult(None, MALFORMED, error=f"line {n}: invalid JSON ({exc.msg})")
                continue
            yield self.audit_record(record)
