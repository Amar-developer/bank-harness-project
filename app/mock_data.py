"""In-memory mock banking data. This is the single source of truth for the POC."""

from __future__ import annotations

import copy
from typing import Any
from threading import RLock
from datetime import datetime
from zoneinfo import ZoneInfo


_INITIAL_ACCOUNTS: dict[str, dict[str, Any]] = {
    "savings": {
        "balance": 200000,
        "status": "ACTIVE",
        "daily_limit": 100000,
        "daily_used": 25000,
    }
}

_INITIAL_BENEFICIARIES: list[dict[str, str]] = [
    {"id": "B1", "name": "John Smith", "status": "ACTIVE"},
    {"id": "B2", "name": "John Luis", "status": "ACTIVE"},
    {"id": "B3", "name": "Aaron Johnson", "status": "ACTIVE"},
    {"id": "B4", "name": "Nick Anderson", "status": "BLOCKED"},
]

accounts: dict[str, dict[str, Any]] = copy.deepcopy(_INITIAL_ACCOUNTS)
beneficiaries: list[dict[str, str]] = copy.deepcopy(_INITIAL_BENEFICIARIES)
transactions: dict[str, dict[str, Any]] = {}

_transaction_counter = 0

# Additional state for the existing three-stage learning project.
TRANSACTIONS: dict[str, dict[str, Any]] = {}
AUDIT_LOG: list[dict[str, Any]] = []
LOCK = RLock()


def today() -> str:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()


_usage_date = today()


def refresh_daily_usage() -> None:
    """Reset daily usage at the start of a new India calendar day."""
    global _usage_date
    with LOCK:
        if _usage_date != today():
            for account in accounts.values():
                account["daily_used"] = 0
            _usage_date = today()


def reset_data() -> None:
    """Restore the original mock state without replacing shared containers."""
    global _usage_date
    with LOCK:
        accounts.clear()
        accounts.update(copy.deepcopy(_INITIAL_ACCOUNTS))
        beneficiaries[:] = copy.deepcopy(_INITIAL_BENEFICIARIES)
        TRANSACTIONS.clear()
        AUDIT_LOG.clear()
        _usage_date = today()
