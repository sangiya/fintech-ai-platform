# fintech-ai-platform

An independent intelligent-finance product: statistical transaction anomaly
detection, explainable risk scoring, fraud case management with a
human-in-the-loop decision step, and retrieval-grounded compliance policy
Q&A. All data is synthetic — no real account holders, transactions, or
employer systems are represented.

## Problem and motivation

Fraud and AML teams need two things that are often in tension: a system
sensitive enough to catch real fraud, and one an investigator can actually
trust — meaning every flag has to come with a reason, not just a score.
This repo builds that combination directly: an unsupervised statistical
baseline per account, a small set of explainable rule-based risk signals,
and a case workflow where the system opens a case but only a human closes
one.

## Business scenario

A retail banking account (`ACC-1001`) has 30 days of ordinary transaction
history — small, regular, same-country purchases. A new transaction arrives:
large, from an unfamiliar merchant, in a country the account has never
transacted in, at 3am. The platform's job is to score it, explain the score,
open a case if warranted, and let an investigator resolve it — while also
answering the investigator's questions about the actual compliance policy
that governs what happens next.

## Architecture

```
fintech_ai_platform/
├── models.py         Account, Transaction, AnomalyScore, RiskAssessment
├── anomaly.py            Per-account MAD-based statistical baseline + scoring
├── risk.py                   Explainable weighted risk scoring (0-100 + reasons)
├── cases.py                      Fraud case state machine (human-in-the-loop)
├── pipeline.py                       Composes anomaly -> risk -> case-opening
├── policy_rag.py                         TF-IDF retrieval over compliance policy docs
├── policy_docs/                              Bundled synthetic compliance policies
├── demo_data.py                                   Seeded synthetic account/transaction generator
├── web.py                                             Local web UI (optional [web] extra)
└── cli.py                                                Command-line entry point
```

```
Transaction ─▶ AccountBaseline (anomaly.py) ─▶ AnomalyScore
                                                    │
Transaction ──────────────────────────────────────▶├─▶ RiskAssessment (risk.py)
Account ───────────────────────────────────────────┘        │
Account history ────────────────────────────────────────────┘        │
                                                                       ▼
                                                        RiskAssessment.tier == "high"?
                                                                       │
                                                                  yes  ▼
                                                            FraudCase opened (cases.py)
                                                                       │
                                                          investigator note / decision
```

## Key design decisions

- **Median absolute deviation, not mean/standard deviation, for the anomaly baseline.**
  Real accounts have a handful of large legitimate transactions (rent,
  payroll) mixed with many small ones; MAD is far less skewed by those
  outliers than a mean-based z-score would be. See `anomaly.py`.
- **Anomaly detection and risk scoring are separate, composable stages.**
  The anomaly score is one input to the risk assessment alongside
  independent rule-based signals (velocity, new payee, country mismatch,
  odd hour) — a transaction can be risky without being a statistical
  anomaly (a first-ever large purchase from a new, high-risk merchant) and
  vice versa.
- **No automatic block/confirm.** `CaseManager` only *opens* a case from a
  high-risk score; only a human `decide()` call can close it as
  `confirmed_fraud` or `cleared`. The model narrows attention, it does not
  make the final call.
- **Policy Q&A is retrieval, not generation.** `policy_rag.py` returns the
  actual matched policy passage via TF-IDF cosine similarity, not an LLM's
  paraphrase of it — an answer can never state a policy that does not
  exist in the bundled documents.
- **Accounts with fewer than 5 prior transactions are never flagged as
  anomalous.** A thin history is not itself suspicious; the baseline simply
  is not reliable yet.

## Functional capabilities

- Build a per-account statistical baseline and score a new transaction's
  deviation from it.
- Assess a transaction's risk 0–100 from five independent, explainable
  signals, each surfaced as a plain-English reason.
- Auto-open a fraud case for high-tier assessments; add investigator notes;
  record a final human decision.
- Answer natural-language questions against bundled AML/KYC/escalation
  policy documents, grounded in the actual retrieved passage.
- CLI and local web UI over all of the above.

## Security and threat model

- **No real PII or account data is bundled or generated realistically enough
  to resemble a real person** — synthetic IDs, fabricated merchant names.
- **The web UI is single-user and in-memory only** — no auth, no
  persistence beyond the running process, not intended for multi-tenant or
  internet-facing deployment.
- **Compliance answers are extractive, not generative** — see policy Q&A
  design decision above; this removes the hallucinated-policy risk class
  entirely for this feature.
- **Threat not in scope:** this repo does not implement transaction
  execution, account authentication, or fund movement — it is a scoring
  and case-management layer, not a payments system.

## AI/ML methodology and evaluation

- **Anomaly detection:** unsupervised, per-account modified z-score against
  a median/MAD baseline (Iglewicz & Hoaglin threshold of 3.5). Evaluated in
  `tests/test_anomaly.py` against both a clearly anomalous outlier and a
  clearly typical amount, plus the insufficient-history edge case.
- **Risk scoring:** rule-based and fully explainable by construction — every
  point awarded has a named reason. Evaluated in `tests/test_risk.py`
  including a "stacked signals" case that reaches the `high` tier.
- **Retrieval:** classic TF-IDF + cosine similarity, the same technique
  used in `ai-nlp-toolkit` and `ai-rag-engine`, evaluated against known
  question/passage pairs in `tests/test_policy_rag.py`.

## API specification

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/cases` | List all fraud cases |
| POST | `/api/assess` | Score an ad hoc transaction against the demo account |
| POST | `/api/cases/{case_id}/decide` | Record a human decision (`confirmed_fraud` / `cleared`) |
| POST | `/api/policy/ask` | Query the bundled compliance policy documents |

## Data model

See `models.py`: `Account`, `Transaction`, `AnomalyScore`, `RiskAssessment`.
`FraudCase` (`cases.py`) additionally tracks `status`
(`open` → `investigating` → `confirmed_fraud` / `cleared`), free-text
`notes`, and `decided_at`.

## Testing pyramid

- Unit tests per module (`test_anomaly.py`, `test_risk.py`, `test_cases.py`,
  `test_policy_rag.py`) covering the deterministic core logic in isolation.
- Integration tests (`test_pipeline.py`) running the full
  assess → maybe-open-case flow against both a normal and a stacked-signal
  transaction.
- End-to-end tests over both interfaces (`test_cli.py`, `test_web.py`).

## CI/CD and DevSecOps pipeline

GitHub Actions (`.github/workflows/ci.yml`) runs ruff (lint + format check),
mypy (strict), and pytest with coverage across Python 3.10–3.12 on every
push and pull request to `main`.

## Deployment

```bash
docker build -t fintech-ai-platform .
docker run -p 8000:8000 fintech-ai-platform
```

No external services required — the policy index and demo account are
built in-process at startup.

## Observability

The CLI and web endpoints return structured JSON (`--json` flag, or native
JSON responses) suitable for piping into a log aggregator; no separate
logging framework is bundled since this is a single-process demo tool.

## Performance benchmarks

Baseline construction and risk assessment are O(history size) per
transaction with no external I/O; on a 30-transaction demo history, a full
`assess → case` cycle completes in well under a millisecond (measured via
the test suite's execution time for `test_pipeline.py`).

## Cost considerations

Zero runtime cost: no LLM API calls, no database, no external services.
The `[web]` extra adds only FastAPI/uvicorn for local serving.

## Failure modes and disaster recovery

The web UI's case list and transaction history are in-memory only and are
lost on process restart — by design, for a local single-user tool. A
production deployment of this pattern would replace `CaseManager`'s
in-memory dict with a durable store; that boundary is intentionally kept
narrow (`cases.py`) so the swap would not touch scoring logic.

## Roadmap

- Persistent case storage (SQLite, matching `ai-analytics-stack`'s pattern).
- A supervised model trained on labeled fraud outcomes, evaluated against
  the current rule-based baseline.
- Multi-tenant hosted variant (`fintech-ai-cloud`), following the same
  library + `-cloud` pairing used elsewhere in this portfolio.

## Install

```bash
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

No runtime dependencies. Add `[web]` to the extras above (e.g. `.[dev,web]`)
for the local web UI.

## Usage

### Web UI

```bash
fintech-ai-platform serve
```

Opens `http://127.0.0.1:8000`: assess an ad hoc transaction against the
demo account's real history, watch a high-risk one open a fraud case, work
that case to a decision, and ask the bundled compliance documents a
question.

### CLI

```bash
fintech-ai-platform demo
fintech-ai-platform assess --amount 1850 --merchant "Unregistered Crypto Kiosk" --country NG --hour 3
fintech-ai-platform ask-policy --question "What happens when a case is confirmed as fraud?"
```

### Library

```python
from fintech_ai_platform.demo_data import build_demo_account, generate_normal_history
from fintech_ai_platform.cases import CaseManager
from fintech_ai_platform.pipeline import process_transaction

account = build_demo_account()
history = generate_normal_history(account.account_id)
manager = CaseManager()
outcome = process_transaction(history[-1], account, history[:-1], manager)
print(outcome.risk.score, outcome.risk.reasons)
```

## Development

```bash
pytest --cov            # tests, no network required
ruff check src tests
ruff format --check src tests
mypy                     # strict
```

## License

MIT © sangiya
