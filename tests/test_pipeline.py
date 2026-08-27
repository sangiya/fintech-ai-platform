from fintech_ai_platform.cases import CaseManager
from fintech_ai_platform.demo_data import (
    build_demo_account,
    generate_normal_history,
    make_suspicious_transaction,
)
from fintech_ai_platform.pipeline import process_transaction


class TestProcessTransaction:
    def test_a_normal_transaction_does_not_open_a_case(self) -> None:
        account = build_demo_account()
        history = generate_normal_history(account.account_id, count=10)
        manager = CaseManager()
        outcome = process_transaction(history[-1], account, history[:-1], manager)
        assert outcome.case is None
        assert outcome.risk.tier in ("low", "medium")

    def test_the_bundled_suspicious_transaction_opens_a_case(self) -> None:
        account = build_demo_account()
        history = generate_normal_history(account.account_id, count=30)
        manager = CaseManager()
        suspicious = make_suspicious_transaction(account.account_id)
        outcome = process_transaction(suspicious, account, history, manager)
        assert outcome.risk.tier == "high"
        assert outcome.case is not None
        assert outcome.case.status == "open"
