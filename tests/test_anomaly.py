from datetime import datetime, timezone

from fintech_ai_platform.anomaly import build_baseline, score_transaction
from fintech_ai_platform.models import Transaction


def _txn(amount: float, i: int = 0) -> Transaction:
    return Transaction(
        transaction_id=f"TXN-{i}",
        account_id="ACC-1",
        amount=amount,
        currency="USD",
        merchant="Test Merchant",
        country="LK",
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


class TestBuildBaseline:
    def test_computes_median_and_mad_from_history(self) -> None:
        history = [_txn(a, i) for i, a in enumerate([10, 12, 11, 10, 13, 12])]
        baseline = build_baseline("ACC-1", history)
        assert baseline.sample_size == 6
        assert baseline.median_amount == 11.5

    def test_empty_history_yields_zeroed_baseline(self) -> None:
        baseline = build_baseline("ACC-1", [])
        assert baseline.sample_size == 0
        assert baseline.median_amount == 0.0


class TestScoreTransaction:
    def test_flags_a_large_deviation_as_anomalous(self) -> None:
        history = [_txn(a, i) for i, a in enumerate([10, 12, 11, 10, 13, 12, 11, 10])]
        baseline = build_baseline("ACC-1", history)
        result = score_transaction(_txn(500.0, 99), baseline)
        assert result.is_anomaly is True
        assert result.method == "modified_z_score"

    def test_does_not_flag_a_typical_amount(self) -> None:
        history = [_txn(a, i) for i, a in enumerate([10, 12, 11, 10, 13, 12, 11, 10])]
        baseline = build_baseline("ACC-1", history)
        result = score_transaction(_txn(11.0, 99), baseline)
        assert result.is_anomaly is False

    def test_insufficient_history_never_flags(self) -> None:
        history = [_txn(a, i) for i, a in enumerate([10, 12])]
        baseline = build_baseline("ACC-1", history)
        result = score_transaction(_txn(5000.0, 99), baseline)
        assert result.is_anomaly is False
        assert result.method == "insufficient_history"
