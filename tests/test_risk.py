from datetime import datetime, timezone

import pytest

from fintech_ai_platform.models import Account, AnomalyScore, Transaction
from fintech_ai_platform.risk import RiskWeights, assess_risk, tier_for_score


def _account() -> Account:
    return Account(
        account_id="ACC-1", home_country="LK", opened_at=datetime(2023, 1, 1, tzinfo=timezone.utc)
    )


def _txn(**overrides: object) -> Transaction:
    defaults: dict[str, object] = dict(
        transaction_id="TXN-1",
        account_id="ACC-1",
        amount=20.0,
        currency="USD",
        merchant="Corner Cafe",
        country="LK",
        timestamp=datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return Transaction(**defaults)  # type: ignore[arg-type]


def _no_anomaly() -> AnomalyScore:
    return AnomalyScore(
        transaction_id="TXN-1",
        method="modified_z_score",
        deviation=0.5,
        is_anomaly=False,
        baseline_median=20.0,
        baseline_mad=2.0,
    )


class TestRiskWeights:
    def test_rejects_weights_that_do_not_sum_to_100(self) -> None:
        with pytest.raises(ValueError, match="must total 100"):
            RiskWeights(anomaly=50, velocity=50, new_payee=50, country_mismatch=0, odd_hour=0)


class TestTierForScore:
    def test_maps_scores_to_tiers(self) -> None:
        assert tier_for_score(80) == "high"
        assert tier_for_score(50) == "medium"
        assert tier_for_score(10) == "low"


class TestAssessRisk:
    def test_a_typical_transaction_scores_low(self) -> None:
        account = _account()
        older = datetime(2026, 5, 25, 14, 0, tzinfo=timezone.utc)
        history = [
            _txn(transaction_id=f"H{i}", merchant="Corner Cafe", timestamp=older) for i in range(6)
        ]
        result = assess_risk(_txn(), account, history, _no_anomaly())
        assert result.tier == "low"
        assert result.score == 0

    def test_country_mismatch_contributes_points_and_a_reason(self) -> None:
        account = _account()
        result = assess_risk(_txn(country="NG"), account, [], _no_anomaly())
        assert result.score == 20
        assert any("country" in r for r in result.reasons)

    def test_new_payee_contributes_when_history_exists(self) -> None:
        account = _account()
        history = [_txn(transaction_id=f"H{i}", merchant="Corner Cafe") for i in range(6)]
        result = assess_risk(_txn(merchant="Unfamiliar Kiosk"), account, history, _no_anomaly())
        assert any("first transaction" in r for r in result.reasons)

    def test_odd_hour_contributes_points(self) -> None:
        account = _account()
        result = assess_risk(
            _txn(timestamp=datetime(2026, 6, 1, 3, 0, tzinfo=timezone.utc)),
            account,
            [],
            _no_anomaly(),
        )
        assert any("outside typical hours" in r for r in result.reasons)

    def test_velocity_flags_three_or_more_transactions_within_an_hour(self) -> None:
        account = _account()
        base = datetime(2026, 6, 1, 14, 0, tzinfo=timezone.utc)
        history = [
            _txn(transaction_id=f"H{i}", timestamp=base.replace(minute=i * 10)) for i in range(3)
        ]
        result = assess_risk(
            _txn(timestamp=base.replace(minute=45)), account, history, _no_anomaly()
        )
        assert any("within the last hour" in r for r in result.reasons)

    def test_stacked_signals_reach_the_high_tier(self) -> None:
        account = _account()
        anomaly = AnomalyScore(
            transaction_id="TXN-1",
            method="modified_z_score",
            deviation=6.0,
            is_anomaly=True,
            baseline_median=20.0,
            baseline_mad=2.0,
        )
        older = datetime(2026, 5, 25, 14, 0, tzinfo=timezone.utc)
        history = [
            _txn(transaction_id=f"H{i}", merchant="Corner Cafe", timestamp=older) for i in range(6)
        ]
        result = assess_risk(
            _txn(
                country="NG",
                merchant="Unregistered Kiosk",
                timestamp=datetime(2026, 6, 1, 3, 0, tzinfo=timezone.utc),
            ),
            account,
            history,
            anomaly,
        )
        assert result.tier == "high"
        assert result.score >= 70
