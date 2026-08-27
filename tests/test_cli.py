import json

import pytest

from fintech_ai_platform.cli import main


class TestInfo:
    def test_prints_repo_metadata(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["info"]) == 0
        assert "FinTech AI Platform" in capsys.readouterr().out

    def test_json_output_is_valid_json(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["info", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["repo"] == "fintech-ai-platform"


class TestDemo:
    def test_demo_flags_the_suspicious_transaction(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["demo", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["suspicious_outcome"]["risk"]["tier"] == "high"
        assert len(payload["open_cases"]) == 1


class TestAssess:
    def test_assesses_an_ad_hoc_transaction(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert (
            main(
                [
                    "assess",
                    "--amount",
                    "15",
                    "--merchant",
                    "Corner Cafe",
                    "--country",
                    "LK",
                    "--json",
                ]
            )
            == 0
        )
        payload = json.loads(capsys.readouterr().out)
        assert payload["risk"]["tier"] == "low"


class TestAskPolicy:
    def test_answers_a_policy_question(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["ask-policy", "--question", "reporting threshold", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert len(payload) == 1
        assert "source" in payload[0]
