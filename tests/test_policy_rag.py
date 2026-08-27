from fintech_ai_platform.policy_rag import load_default_index


class TestPolicyIndex:
    def test_retrieves_the_relevant_passage_for_a_threshold_question(self) -> None:
        index = load_default_index()
        answers = index.query("What is the reporting threshold for a large transaction?", top_k=1)
        assert len(answers) == 1
        assert "10000" in answers[0].passage

    def test_retrieves_the_relevant_passage_for_a_confirmed_fraud_question(self) -> None:
        index = load_default_index()
        answers = index.query("What happens when a case is confirmed as fraud?", top_k=1)
        normalized = " ".join(answers[0].passage.split())
        assert "enhanced monitoring" in normalized

    def test_top_k_limits_the_number_of_results(self) -> None:
        index = load_default_index()
        answers = index.query("account", top_k=2)
        assert len(answers) <= 2

    def test_an_unrelated_query_still_returns_the_best_available_match(self) -> None:
        index = load_default_index()
        answers = index.query("banana bicycle spreadsheet", top_k=1)
        assert len(answers) == 1
