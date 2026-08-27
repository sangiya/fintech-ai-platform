"""Synthetic accounts and transaction history for demos and tests.

All data here is fabricated -- no real account numbers, names, or amounts.
Generation is seeded so a demo run and its test assertions are reproducible.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from .models import Account, Transaction

__all__ = ["build_demo_account", "generate_normal_history", "make_suspicious_transaction"]

_MERCHANTS = ("Greenline Grocers", "Cedar Coffee", "Union Rail Pass", "Harbor Utilities")
_HOME_COUNTRY = "LK"


def build_demo_account(account_id: str = "ACC-1001") -> Account:
    return Account(
        account_id=account_id,
        home_country=_HOME_COUNTRY,
        opened_at=datetime(2023, 1, 10, tzinfo=timezone.utc),
    )


def generate_normal_history(
    account_id: str, count: int = 30, seed: int = 7, as_of: datetime | None = None
) -> list[Transaction]:
    """Generate a plausible history of small, regular, same-country transactions."""
    rng = random.Random(seed)
    as_of = as_of or datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    history: list[Transaction] = []
    for i in range(count):
        history.append(
            Transaction(
                transaction_id=f"TXN-NORMAL-{i:04d}",
                account_id=account_id,
                amount=round(rng.uniform(8.0, 60.0), 2),
                currency="USD",
                merchant=rng.choice(_MERCHANTS),
                country=_HOME_COUNTRY,
                timestamp=as_of - timedelta(days=count - i, hours=rng.randint(9, 20)),
            )
        )
    return history


def make_suspicious_transaction(account_id: str, as_of: datetime | None = None) -> Transaction:
    """A single transaction with several risk signals stacked: large amount,
    unfamiliar merchant, foreign country, and an unusual hour."""
    as_of = as_of or datetime(2026, 6, 1, 3, 0, tzinfo=timezone.utc)
    return Transaction(
        transaction_id="TXN-SUSPECT-0001",
        account_id=account_id,
        amount=1850.00,
        currency="USD",
        merchant="Unregistered Crypto Kiosk",
        country="NG",
        timestamp=as_of,
    )
