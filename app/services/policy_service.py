"""Stage 2: deterministic business rules, independent of the LLM."""
from ..mock_data import accounts, beneficiaries, refresh_daily_usage, today


def validate_transfer(beneficiary_id: str, amount: int) -> dict:
    """Return a policy decision. Caller holds the mock database lock."""
    refresh_daily_usage()
    account = accounts["savings"]
    if account["status"] != "ACTIVE":
        return {"status": "REJECTED", "reason": "Account is not active."}
    if type(amount) is not int or amount <= 0:
        return {"status": "REJECTED", "reason": "Amount must be a positive whole rupee value."}
    beneficiary = next((b for b in beneficiaries if b["id"] == beneficiary_id), None)
    if not beneficiary or beneficiary["status"] != "ACTIVE":
        return {"status": "REJECTED", "reason": "Beneficiary is unknown or blocked."}
    if amount > account["balance"]:
        return {"status": "REJECTED", "reason": "Insufficient balance."}
    if account["daily_used"] + amount > account["daily_limit"]:
        return {"status": "REJECTED", "reason": "Daily transfer limit exceeded."}
    return {"status": "VALID"}
