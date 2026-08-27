"""A local, single-user web UI over risk assessment, case management, and policy Q&A.

No auth, no persistence beyond one running server process's in-memory case
list, no multi-tenancy -- a developer/learning tool run on one machine.
FastAPI serves both the JSON endpoints and a single static HTML/JS page
directly.

The demo account and its transaction history are held in memory for the
life of the server process (mirroring ``ai-rag-demo``'s session pattern),
so scoring an ad hoc transaction and then working the resulting case
through to a decision behaves like one continuous session.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .cases import CaseManager
from .demo_data import build_demo_account, generate_normal_history
from .models import Transaction
from .pipeline import process_transaction
from .policy_rag import load_default_index

__all__ = ["create_app"]


class AssessRequest(BaseModel):
    amount: float
    merchant: str
    country: str = "LK"
    hour: int = 14


class CaseDecisionRequest(BaseModel):
    decision: str


class PolicyQuestion(BaseModel):
    question: str
    top_k: int = 2


class _Session:
    def __init__(self) -> None:
        self.account = build_demo_account()
        self.history: list[Transaction] = generate_normal_history(self.account.account_id)
        self.manager = CaseManager()
        self.next_txn_id = 1


_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>FinTech AI Platform</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #18181b; }
  h1 { font-size: 1.25rem; }
  h2 { font-size: 1rem; margin-top: 2.5rem; border-top: 1px solid #e4e4e7; padding-top: 1.5rem; }
  input, textarea { font-size: 0.85rem; padding: 0.4rem; border: 1px solid #d4d4d8; border-radius: 6px; width: 100%; box-sizing: border-box; margin-top: 0.3rem; font-family: inherit; }
  button { background: #18181b; color: white; border: none; border-radius: 6px; padding: 0.4rem 0.9rem; cursor: pointer; font-size: 0.85rem; margin-top: 0.6rem; }
  button:hover { background: #3f3f46; }
  button.secondary { background: #e4e4e7; color: #18181b; }
  .card { border: 1px solid #e4e4e7; border-radius: 8px; padding: 0.75rem 1rem; margin-top: 0.75rem; font-size: 0.85rem; }
  .tier-high { border-left: 3px solid #b91c1c; }
  .tier-medium { border-left: 3px solid #b45309; }
  .tier-low { border-left: 3px solid #047857; }
  pre { font-size: 0.78rem; background: #fafafa; border: 1px solid #e4e4e7; border-radius: 6px; padding: 0.6rem; overflow-x: auto; white-space: pre-wrap; }
  .row { display: flex; gap: 0.75rem; }
  .row > div { flex: 1; }
</style>
</head>
<body>
<h1>FinTech AI Platform</h1>
<p style="font-size:0.8rem;color:#71717a;">Demo account ACC-1001 has 30 days of normal transaction history preloaded. Assessments below run the real anomaly + risk pipeline against that history.</p>

<h2>Assess a transaction</h2>
<div class="row">
  <div>
    <label>Amount (USD)</label>
    <input id="amount" type="number" value="1850">
    <label>Merchant</label>
    <input id="merchant" value="Unregistered Crypto Kiosk">
    <label>Country</label>
    <input id="country" value="NG">
    <label>Hour (0-23)</label>
    <input id="hour" type="number" value="3">
    <button onclick="assess()">Assess risk</button>
  </div>
  <div id="assess-result"></div>
</div>

<h2>Fraud cases</h2>
<button onclick="loadCases()">Refresh cases</button>
<div id="cases"></div>

<h2>Compliance policy Q&A</h2>
<input id="policy-question" value="What happens when a case is confirmed as fraud?">
<button onclick="askPolicy()">Ask</button>
<pre id="policy-result"></pre>

<script>
async function post(url, body) {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'request failed');
  return data;
}
async function get(url) {
  const res = await fetch(url);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'request failed');
  return data;
}

function tierClass(tier) { return 'card tier-' + tier; }

async function assess() {
  const body = {
    amount: parseFloat(document.getElementById('amount').value),
    merchant: document.getElementById('merchant').value,
    country: document.getElementById('country').value,
    hour: parseInt(document.getElementById('hour').value, 10),
  };
  const data = await post('/api/assess', body);
  const div = document.getElementById('assess-result');
  const risk = data.risk;
  let html = `<div class="${tierClass(risk.tier)}"><strong>score ${risk.score} (${risk.tier})</strong><ul>`;
  risk.reasons.forEach(r => { html += `<li>${r}</li>`; });
  html += '</ul>';
  if (data.case) html += `<div>case opened: <strong>${data.case.case_id}</strong></div>`;
  html += '</div>';
  div.innerHTML = html;
  loadCases();
}

async function loadCases() {
  const cases = await get('/api/cases');
  const div = document.getElementById('cases');
  if (cases.length === 0) { div.innerHTML = '<p style="font-size:0.85rem;color:#71717a;">No cases open.</p>'; return; }
  div.innerHTML = '';
  cases.forEach(c => {
    const card = document.createElement('div');
    card.className = 'card';
    card.innerHTML = `<strong>${c.case_id}</strong> -- score ${c.risk_score}, status ${c.status}<br>` +
      c.reasons.map(r => `- ${r}`).join('<br>');
    if (c.status !== 'confirmed_fraud' && c.status !== 'cleared') {
      const confirmBtn = document.createElement('button');
      confirmBtn.textContent = 'Confirm fraud';
      confirmBtn.onclick = () => decide(c.case_id, 'confirmed_fraud');
      const clearBtn = document.createElement('button');
      clearBtn.className = 'secondary';
      clearBtn.textContent = 'Clear';
      clearBtn.onclick = () => decide(c.case_id, 'cleared');
      card.appendChild(document.createElement('br'));
      card.appendChild(confirmBtn);
      card.appendChild(clearBtn);
    }
    div.appendChild(card);
  });
}

async function decide(caseId, decision) {
  await post(`/api/cases/${caseId}/decide`, { decision });
  loadCases();
}

async function askPolicy() {
  const question = document.getElementById('policy-question').value;
  const data = await post('/api/policy/ask', { question, top_k: 2 });
  document.getElementById('policy-result').textContent = JSON.stringify(data, null, 2);
}

loadCases();
</script>
</body>
</html>
"""


def create_app() -> FastAPI:
    app = FastAPI(title="FinTech AI Platform")
    session = _Session()
    policy_index = load_default_index()

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return _PAGE

    @app.post("/api/assess")
    def assess(request: AssessRequest) -> dict[str, Any]:
        session.next_txn_id += 1
        transaction = Transaction(
            transaction_id=f"TXN-WEB-{session.next_txn_id:04d}",
            account_id=session.account.account_id,
            amount=request.amount,
            currency="USD",
            merchant=request.merchant,
            country=request.country,
            timestamp=datetime(2026, 6, 2, request.hour, 0, tzinfo=timezone.utc),
        )
        outcome = process_transaction(
            transaction, session.account, session.history, session.manager
        )
        session.history.append(transaction)
        return outcome.as_dict()

    @app.get("/api/cases")
    def list_cases() -> list[dict[str, Any]]:
        return [c.as_dict() for c in session.manager.list_cases()]

    @app.post("/api/cases/{case_id}/decide")
    def decide_case(case_id: str, request: CaseDecisionRequest) -> dict[str, Any]:
        if request.decision not in ("confirmed_fraud", "cleared"):
            raise HTTPException(
                status_code=400, detail="decision must be confirmed_fraud or cleared"
            )
        try:
            case = session.manager.decide(case_id, request.decision)  # type: ignore[arg-type]
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return case.as_dict()

    @app.post("/api/policy/ask")
    def ask_policy(request: PolicyQuestion) -> list[dict[str, Any]]:
        return [a.as_dict() for a in policy_index.query(request.question, top_k=request.top_k)]

    return app
