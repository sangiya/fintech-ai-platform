"""End-to-end pipeline: baseline, anomaly score, risk assessment, case opening.

Each stage is independently testable and independently importable; this
module is the composition of them in the order that makes sense for scoring
one incoming transaction, not a place where new logic belongs.
"""

from __future__ import annotations

from dataclasses import dataclass

from .anomaly import build_baseline, score_transaction
from .cases import CaseManager, FraudCase
from .models import Account, AnomalyScore, RiskAssessment, Transaction
from .risk import DEFAULT_WEIGHTS, RiskWeights, assess_risk

__all__ = ["TransactionOutcome", "process_transaction"]


@dataclass(frozen=True, slots=True)
class TransactionOutcome:
    transaction: Transaction
    anomaly: AnomalyScore
    risk: RiskAssessment
    case: FraudCase | None

    def as_dict(self) -> dict[str, object]:
        return {
            "transaction": self.transaction.as_dict(),
            "anomaly": self.anomaly.as_dict(),
            "risk": self.risk.as_dict(),
            "case": self.case.as_dict() if self.case else None,
        }


def process_transaction(
    transaction: Transaction,
    account: Account,
    account_history: list[Transaction],
    case_manager: CaseManager,
    weights: RiskWeights = DEFAULT_WEIGHTS,
) -> TransactionOutcome:
    """Run one transaction through the full assess -> maybe-open-case pipeline."""
    baseline = build_baseline(transaction.account_id, account_history)
    anomaly = score_transaction(transaction, baseline)
    risk = assess_risk(transaction, account, account_history, anomaly, weights)
    case = case_manager.maybe_open_case(transaction, risk)
    return TransactionOutcome(transaction=transaction, anomaly=anomaly, risk=risk, case=case)
