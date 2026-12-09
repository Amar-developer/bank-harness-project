"""Read-only banking operations shared by REST endpoints and ADK tools."""
from ..mock_data import accounts, beneficiaries, LOCK, refresh_daily_usage


def get_balance() -> dict:
    """Return the current mock account and available balance in INR."""
    with LOCK:
        refresh_daily_usage()
        return {"status": "OK", "account": "savings", **{
            ("account_status" if k == "status" else k): v
            for k, v in accounts["savings"].items()
        }, "currency": "INR"}


def find_beneficiaries(name: str = "") -> dict:
    """Find registered beneficiaries by partial name; empty name lists everyone."""
    with LOCK:
        return {"status": "OK", "beneficiaries": [
            dict(b) for b in beneficiaries
            if name.casefold() in b["name"].casefold()
        ]}
