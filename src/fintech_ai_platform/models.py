"""Core data model: accounts, transactions, and their assessment results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime

__all__ = [
    "Account",
    "AnomalyScore",
    "RiskAssessment",
    "Transaction",
]


@dataclass(frozen=True, slots=True)
class Account:
    account_id: str
    home_country: str
    opened_at: datetime

    def as_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["opened_at"] = self.opened_at.isoformat()
        return payload


@dataclass(frozen=True, slots=True)
class Transaction:
    transaction_id: str
    account_id: str
    amount: float
    currency: str
    merchant: str
    country: str
    timestamp: datetime

    def as_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["timestamp"] = self.timestamp.isoformat()
        return payload


@dataclass(frozen=True, slots=True)
class AnomalyScore:
    """A statistical baseline comparison, independent of rule-based risk signals."""

    transaction_id: str
    method: str
    deviation: float
    is_anomaly: bool
    baseline_median: float
    baseline_mad: float

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    """A 0-100 explainable risk score for one transaction."""

    transaction_id: str
    score: int
    tier: str
    reasons: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["reasons"] = list(self.reasons)
        return payload
