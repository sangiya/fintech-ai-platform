"""Fraud case management: auto-opened from high-risk transactions, resolved by a human.

A risk score alone is not a fraud decision -- it is a trigger for human
review. ``CaseManager`` auto-opens a case when a transaction's risk tier is
``high``, and only a human decision (``confirm`` or ``clear``) can close it.
There is no automatic-block/automatic-confirm path: the model narrows an
investigator's attention, it does not replace their judgment.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from typing import Literal

from .models import RiskAssessment, Transaction

__all__ = ["CaseManager", "FraudCase"]

CaseStatus = Literal["open", "investigating", "confirmed_fraud", "cleared"]

_OPEN_TIER = "high"


@dataclass(frozen=True, slots=True)
class FraudCase:
    case_id: str
    transaction_id: str
    account_id: str
    risk_score: int
    reasons: tuple[str, ...]
    status: CaseStatus
    opened_at: datetime
    notes: tuple[str, ...] = field(default_factory=tuple)
    decided_at: datetime | None = None

    def as_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["reasons"] = list(self.reasons)
        payload["notes"] = list(self.notes)
        payload["opened_at"] = self.opened_at.isoformat()
        payload["decided_at"] = self.decided_at.isoformat() if self.decided_at else None
        return payload


class CaseManager:
    """In-memory fraud case store. Not persisted -- see ``web.py`` for scope."""

    def __init__(self) -> None:
        self._cases: dict[str, FraudCase] = {}
        self._next_id = 1

    def maybe_open_case(
        self, transaction: Transaction, assessment: RiskAssessment
    ) -> FraudCase | None:
        """Open a case if the assessment's tier warrants human review."""
        if assessment.tier != _OPEN_TIER:
            return None
        case_id = f"CASE-{self._next_id:05d}"
        self._next_id += 1
        case = FraudCase(
            case_id=case_id,
            transaction_id=transaction.transaction_id,
            account_id=transaction.account_id,
            risk_score=assessment.score,
            reasons=assessment.reasons,
            status="open",
            opened_at=datetime.now(timezone.utc),
        )
        self._cases[case_id] = case
        return case

    def list_cases(self, status: CaseStatus | None = None) -> list[FraudCase]:
        cases = list(self._cases.values())
        if status is not None:
            cases = [c for c in cases if c.status == status]
        return sorted(cases, key=lambda c: c.case_id)

    def get_case(self, case_id: str) -> FraudCase:
        if case_id not in self._cases:
            raise ValueError(f"unknown case {case_id!r}")
        return self._cases[case_id]

    def add_note(self, case_id: str, note: str) -> FraudCase:
        case = self.get_case(case_id)
        updated = replace(case, notes=(*case.notes, note), status="investigating")
        self._cases[case_id] = updated
        return updated

    def decide(self, case_id: str, decision: Literal["confirmed_fraud", "cleared"]) -> FraudCase:
        """Record a human decision, closing the case."""
        case = self.get_case(case_id)
        updated = replace(case, status=decision, decided_at=datetime.now(timezone.utc))
        self._cases[case_id] = updated
        return updated
