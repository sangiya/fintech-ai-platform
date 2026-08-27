from datetime import datetime, timezone

import pytest

from fintech_ai_platform.cases import CaseManager
from fintech_ai_platform.models import RiskAssessment, Transaction


def _txn() -> Transaction:
    return Transaction(
        transaction_id="TXN-1",
        account_id="ACC-1",
        amount=1000.0,
        currency="USD",
        merchant="Kiosk",
        country="NG",
        timestamp=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )


class TestMaybeOpenCase:
    def test_opens_a_case_for_a_high_tier_assessment(self) -> None:
        manager = CaseManager()
        assessment = RiskAssessment(transaction_id="TXN-1", score=85, tier="high", reasons=("x",))
        case = manager.maybe_open_case(_txn(), assessment)
        assert case is not None
        assert case.status == "open"
        assert case.case_id == "CASE-00001"

    def test_does_not_open_a_case_for_a_low_tier_assessment(self) -> None:
        manager = CaseManager()
        assessment = RiskAssessment(transaction_id="TXN-1", score=10, tier="low", reasons=())
        case = manager.maybe_open_case(_txn(), assessment)
        assert case is None


class TestCaseLifecycle:
    def test_add_note_moves_case_to_investigating(self) -> None:
        manager = CaseManager()
        assessment = RiskAssessment(transaction_id="TXN-1", score=85, tier="high", reasons=("x",))
        case = manager.maybe_open_case(_txn(), assessment)
        assert case is not None
        updated = manager.add_note(case.case_id, "checked travel notifications, none found")
        assert updated.status == "investigating"
        assert updated.notes == ("checked travel notifications, none found",)

    def test_decide_confirmed_fraud_closes_the_case(self) -> None:
        manager = CaseManager()
        assessment = RiskAssessment(transaction_id="TXN-1", score=85, tier="high", reasons=("x",))
        case = manager.maybe_open_case(_txn(), assessment)
        assert case is not None
        decided = manager.decide(case.case_id, "confirmed_fraud")
        assert decided.status == "confirmed_fraud"
        assert decided.decided_at is not None

    def test_decide_cleared_closes_the_case(self) -> None:
        manager = CaseManager()
        assessment = RiskAssessment(transaction_id="TXN-1", score=85, tier="high", reasons=("x",))
        case = manager.maybe_open_case(_txn(), assessment)
        assert case is not None
        decided = manager.decide(case.case_id, "cleared")
        assert decided.status == "cleared"

    def test_get_case_raises_for_an_unknown_id(self) -> None:
        manager = CaseManager()
        with pytest.raises(ValueError, match="unknown case"):
            manager.get_case("CASE-99999")

    def test_list_cases_filters_by_status(self) -> None:
        manager = CaseManager()
        assessment = RiskAssessment(transaction_id="TXN-1", score=85, tier="high", reasons=("x",))
        case = manager.maybe_open_case(_txn(), assessment)
        assert case is not None
        manager.decide(case.case_id, "cleared")
        assert manager.list_cases(status="cleared") == [manager.get_case(case.case_id)]
        assert manager.list_cases(status="open") == []
