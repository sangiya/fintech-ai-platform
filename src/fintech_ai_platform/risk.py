"""Weighted, explainable transaction risk scoring.

Scores a transaction 0-100 from independent signals -- statistical anomaly,
transaction velocity, an unfamiliar payee, a country mismatch, and an unusual
hour -- rather than one opaque model output. Each signal's contribution is
retained as a ``reason``, mirroring the pattern used for lead scoring in
``ai-lead-ops-core``: an investigator (or a test) can see exactly why a
transaction scored the way it did.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Final

from .models import Account, AnomalyScore, RiskAssessment, Transaction

__all__ = ["RiskWeights", "assess_risk", "tier_for_score"]

_VELOCITY_WINDOW = timedelta(hours=1)
_NIGHT_START_HOUR = 1
_NIGHT_END_HOUR = 5

_TIER_THRESHOLDS: Final[tuple[tuple[int, str], ...]] = (
    (70, "high"),
    (35, "medium"),
    (0, "low"),
)


@dataclass(frozen=True, slots=True)
class RiskWeights:
    """Maximum points each signal can contribute. Must total 100."""

    anomaly: int = 30
    velocity: int = 20
    new_payee: int = 15
    country_mismatch: int = 20
    odd_hour: int = 15

    def __post_init__(self) -> None:
        total = (
            self.anomaly + self.velocity + self.new_payee + self.country_mismatch + self.odd_hour
        )
        if total != 100:
            raise ValueError(f"risk weights must total 100, got {total}")


DEFAULT_WEIGHTS: Final[RiskWeights] = RiskWeights()


def tier_for_score(score: int) -> str:
    for threshold, tier in _TIER_THRESHOLDS:
        if score >= threshold:
            return tier
    return "low"  # pragma: no cover - unreachable given a 0-anchored threshold table


def assess_risk(
    transaction: Transaction,
    account: Account,
    account_history: list[Transaction],
    anomaly: AnomalyScore,
    weights: RiskWeights = DEFAULT_WEIGHTS,
) -> RiskAssessment:
    """Assess a transaction's risk from an anomaly score plus rule-based signals.

    Args:
        account_history: Prior transactions for this account, used for
            velocity and payee-familiarity checks. Should not include the
            transaction being assessed.
    """
    score = 0
    reasons: list[str] = []

    if anomaly.is_anomaly:
        anomaly_points = weights.anomaly
        score += anomaly_points
        reasons.append(
            f"amount deviates {abs(anomaly.deviation):.1f} MAD from account baseline "
            f"contributed {anomaly_points} point(s)"
        )

    recent = [
        t
        for t in account_history
        if t.account_id == transaction.account_id
        and timedelta(0) <= (transaction.timestamp - t.timestamp) <= _VELOCITY_WINDOW
    ]
    if len(recent) >= 3:
        velocity_points = weights.velocity
        score += velocity_points
        reasons.append(
            f"{len(recent)} prior transaction(s) within the last hour "
            f"contributed {velocity_points} point(s)"
        )

    known_merchants = {
        t.merchant for t in account_history if t.account_id == transaction.account_id
    }
    if account_history and transaction.merchant not in known_merchants:
        payee_points = weights.new_payee
        score += payee_points
        reasons.append(
            f"first transaction with {transaction.merchant!r} contributed {payee_points} point(s)"
        )

    if transaction.country != account.home_country:
        country_points = weights.country_mismatch
        score += country_points
        reasons.append(
            f"transaction country {transaction.country!r} differs from home country "
            f"{account.home_country!r}, contributed {country_points} point(s)"
        )

    if _NIGHT_START_HOUR <= transaction.timestamp.hour < _NIGHT_END_HOUR:
        odd_hour_points = weights.odd_hour
        score += odd_hour_points
        reasons.append(
            f"transaction at {transaction.timestamp.hour:02d}:00 is outside typical hours, "
            f"contributed {odd_hour_points} point(s)"
        )

    score = min(100, score)
    return RiskAssessment(
        transaction_id=transaction.transaction_id,
        score=score,
        tier=tier_for_score(score),
        reasons=tuple(reasons),
    )
