"""Per-account statistical anomaly detection over transaction amounts.

Uses the median and median absolute deviation (MAD) of an account's
transaction-amount history rather than mean/standard-deviation, since MAD is
far less skewed by the handful of large legitimate transactions (rent,
payroll) that appear in real accounts alongside many small ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from .models import AnomalyScore, Transaction

__all__ = ["AccountBaseline", "build_baseline", "score_transaction"]

#: A modified z-score above this threshold (Iglewicz & Hoaglin's rule of
#: thumb) is flagged as anomalous.
_ANOMALY_THRESHOLD = 3.5
#: MAD is scaled by this constant to approximate a normal distribution's
#: standard deviation, matching the standard modified z-score formula.
_MAD_SCALE = 0.6745
#: A MAD of exactly zero (e.g. one prior transaction, or many identical
#: amounts) would divide by zero; substitute a small floor instead.
_MIN_MAD = 1e-6


@dataclass(frozen=True, slots=True)
class AccountBaseline:
    account_id: str
    median_amount: float
    mad: float
    sample_size: int


def build_baseline(account_id: str, history: list[Transaction]) -> AccountBaseline:
    """Build a baseline from an account's prior transaction amounts.

    Args:
        history: Prior transactions for this account, most recent last.
            The transaction being scored should not be included.
    """
    amounts = [t.amount for t in history if t.account_id == account_id]
    if not amounts:
        return AccountBaseline(account_id=account_id, median_amount=0.0, mad=0.0, sample_size=0)
    center = median(amounts)
    mad = median(abs(a - center) for a in amounts)
    return AccountBaseline(
        account_id=account_id, median_amount=center, mad=mad, sample_size=len(amounts)
    )


def score_transaction(transaction: Transaction, baseline: AccountBaseline) -> AnomalyScore:
    """Score one transaction's amount against its account's baseline.

    Accounts with fewer than 5 prior transactions have too little history for
    a reliable baseline, so they are never flagged -- an empty or thin
    history should not itself be treated as suspicious.
    """
    if baseline.sample_size < 5:
        return AnomalyScore(
            transaction_id=transaction.transaction_id,
            method="insufficient_history",
            deviation=0.0,
            is_anomaly=False,
            baseline_median=baseline.median_amount,
            baseline_mad=baseline.mad,
        )

    mad = max(baseline.mad, _MIN_MAD)
    modified_z_score = _MAD_SCALE * (transaction.amount - baseline.median_amount) / mad
    return AnomalyScore(
        transaction_id=transaction.transaction_id,
        method="modified_z_score",
        deviation=round(modified_z_score, 4),
        is_anomaly=abs(modified_z_score) > _ANOMALY_THRESHOLD,
        baseline_median=baseline.median_amount,
        baseline_mad=baseline.mad,
    )
