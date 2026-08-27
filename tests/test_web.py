from fastapi.testclient import TestClient

from fintech_ai_platform.web import create_app


def _client() -> TestClient:
    return TestClient(create_app())


class TestIndex:
    def test_serves_html(self) -> None:
        response = _client().get("/")
        assert response.status_code == 200
        assert "FinTech AI Platform" in response.text


class TestAssess:
    def test_a_suspicious_transaction_opens_a_case(self) -> None:
        client = _client()
        response = client.post(
            "/api/assess",
            json={
                "amount": 1850,
                "merchant": "Unregistered Crypto Kiosk",
                "country": "NG",
                "hour": 3,
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["risk"]["tier"] == "high"
        assert body["case"] is not None

    def test_a_typical_transaction_does_not_open_a_case(self) -> None:
        client = _client()
        response = client.post(
            "/api/assess",
            json={"amount": 20, "merchant": "Greenline Grocers", "country": "LK", "hour": 14},
        )
        assert response.status_code == 200
        assert response.json()["case"] is None


class TestCases:
    def test_lists_and_decides_a_case(self) -> None:
        client = _client()
        client.post(
            "/api/assess",
            json={
                "amount": 1850,
                "merchant": "Unregistered Crypto Kiosk",
                "country": "NG",
                "hour": 3,
            },
        )
        cases = client.get("/api/cases").json()
        assert len(cases) == 1
        case_id = cases[0]["case_id"]

        decide_response = client.post(f"/api/cases/{case_id}/decide", json={"decision": "cleared"})
        assert decide_response.status_code == 200
        assert decide_response.json()["status"] == "cleared"

    def test_400_for_an_invalid_decision(self) -> None:
        client = _client()
        client.post(
            "/api/assess",
            json={
                "amount": 1850,
                "merchant": "Unregistered Crypto Kiosk",
                "country": "NG",
                "hour": 3,
            },
        )
        case_id = client.get("/api/cases").json()[0]["case_id"]
        response = client.post(f"/api/cases/{case_id}/decide", json={"decision": "maybe"})
        assert response.status_code == 400

    def test_404_for_an_unknown_case(self) -> None:
        response = _client().post("/api/cases/CASE-99999/decide", json={"decision": "cleared"})
        assert response.status_code == 404


class TestPolicyAsk:
    def test_answers_a_policy_question(self) -> None:
        response = _client().post(
            "/api/policy/ask", json={"question": "reporting threshold", "top_k": 1}
        )
        assert response.status_code == 200
        assert len(response.json()) == 1
