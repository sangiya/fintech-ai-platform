"""Command-line entry point for fintech-ai-platform."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from .cases import CaseManager
from .demo_data import build_demo_account, generate_normal_history, make_suspicious_transaction
from .models import Transaction
from .pipeline import process_transaction
from .policy_rag import load_default_index

LEARNING_SOURCE = "2026 GitHub Portfolio Master Plan -- FinTech flagship"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fintech-ai-platform",
        description="Explainable transaction risk scoring, fraud case management, and policy Q&A",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    info = subcommands.add_parser("info", help="print repo metadata")
    info.add_argument("--json", action="store_true")

    demo = subcommands.add_parser(
        "demo", help="score a normal history plus one suspicious transaction"
    )
    demo.add_argument("--json", action="store_true")

    assess = subcommands.add_parser(
        "assess", help="assess one ad hoc transaction against the demo account's history"
    )
    assess.add_argument("--amount", type=float, required=True)
    assess.add_argument("--merchant", required=True)
    assess.add_argument("--country", default="LK")
    assess.add_argument("--hour", type=int, default=14, help="hour of day, 0-23")
    assess.add_argument("--json", action="store_true")

    ask = subcommands.add_parser("ask-policy", help="query the bundled compliance policy docs")
    ask.add_argument("--question", required=True)
    ask.add_argument("--top-k", type=int, default=1)
    ask.add_argument("--json", action="store_true")

    serve_cmd = subcommands.add_parser(
        "serve", help="run the local web UI (requires the [web] extra)"
    )
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    return parser


def _run_demo(args: argparse.Namespace) -> dict[str, Any]:
    account = build_demo_account()
    history = generate_normal_history(account.account_id)
    manager = CaseManager()

    outcomes = []
    running_history: list[Transaction] = []
    for transaction in history:
        outcome = process_transaction(transaction, account, running_history, manager)
        running_history.append(transaction)
        outcomes.append(outcome)

    suspicious = make_suspicious_transaction(account.account_id)
    suspicious_outcome = process_transaction(suspicious, account, running_history, manager)

    return {
        "account": account.as_dict(),
        "normal_transactions_scored": len(outcomes),
        "suspicious_outcome": suspicious_outcome.as_dict(),
        "open_cases": [c.as_dict() for c in manager.list_cases()],
    }


def _run_assess(args: argparse.Namespace) -> dict[str, Any]:
    account = build_demo_account()
    history = generate_normal_history(account.account_id)
    manager = CaseManager()
    transaction = Transaction(
        transaction_id="TXN-ADHOC-0001",
        account_id=account.account_id,
        amount=args.amount,
        currency="USD",
        merchant=args.merchant,
        country=args.country,
        timestamp=datetime(2026, 6, 2, args.hour, 0, tzinfo=timezone.utc),
    )
    outcome = process_transaction(transaction, account, history, manager)
    return outcome.as_dict()


def _run_ask_policy(args: argparse.Namespace) -> list[dict[str, Any]]:
    index = load_default_index()
    return [answer.as_dict() for answer in index.query(args.question, top_k=args.top_k)]


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "info":
        payload = {
            "repo": "fintech-ai-platform",
            "learning_source": LEARNING_SOURCE,
            "capabilities": [
                "statistical transaction anomaly detection",
                "explainable rule-based risk scoring",
                "fraud case management with human-in-the-loop decisions",
                "compliance policy retrieval (RAG)",
            ],
            "status": "active",
        }
        if args.json:
            print(json.dumps(payload, indent=2))
            return 0
        print("FinTech AI Platform")
        print("reference:", payload["learning_source"])
        for capability in payload["capabilities"]:
            print("-", capability)
        return 0

    if args.command == "demo":
        result = _run_demo(args)
        if args.json:
            print(json.dumps(result, indent=2))
            return 0
        print(f"account: {result['account']['account_id']}")
        print(f"normal transactions scored: {result['normal_transactions_scored']}")
        outcome = result["suspicious_outcome"]
        print()
        print("suspicious transaction:")
        print(f"  risk score: {outcome['risk']['score']} ({outcome['risk']['tier']})")
        for reason in outcome["risk"]["reasons"]:
            print(f"    - {reason}")
        if outcome["case"]:
            print(
                f"  case opened: {outcome['case']['case_id']} (status={outcome['case']['status']})"
            )
        return 0

    if args.command == "assess":
        result = _run_assess(args)
        if args.json:
            print(json.dumps(result, indent=2))
            return 0
        print(f"risk score: {result['risk']['score']} ({result['risk']['tier']})")
        for reason in result["risk"]["reasons"]:
            print(f"  - {reason}")
        if result["case"]:
            print(f"case opened: {result['case']['case_id']}")
        return 0

    if args.command == "ask-policy":
        answers = _run_ask_policy(args)
        if args.json:
            print(json.dumps(answers, indent=2))
            return 0
        for answer in answers:
            print(f"[{answer['source']}] (score={answer['score']})")
            print(answer["passage"])
            print()
        return 0

    if args.command == "serve":
        try:
            import uvicorn

            from .web import create_app
        except ImportError:
            print(
                "the web UI needs the [web] extra: pip install 'fintech-ai-platform[web]'",
                file=sys.stderr,
            )
            return 1
        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
