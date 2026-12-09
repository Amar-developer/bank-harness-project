"""Mock transfer execution and Stage 3 pending transaction lifecycle."""
from datetime import datetime, timezone
from uuid import uuid4
from ..mock_data import accounts, beneficiaries, TRANSACTIONS, AUDIT_LOG, LOCK, refresh_daily_usage
from .policy_service import validate_transfer, today

APPROVAL_TTL_SECONDS = 300


def _audit(action, status, beneficiary_id=None, amount=None, transaction_id=None, reason=None):
    """Record one transfer decision without storing session identifiers."""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "status": status,
        "beneficiary_id": beneficiary_id,
        "amount": amount,
        "transaction_id": transaction_id,
    }
    if reason:
        entry["reason"] = reason
    AUDIT_LOG.append(entry)


def get_audit_log() -> dict:
    """Return a snapshot of recent mock transfer decisions."""
    with LOCK:
        return {"entries": [dict(entry) for entry in AUDIT_LOG]}


def _new_transaction(beneficiary_id, amount, status, owner=None):
    tx = {
        "transaction_id": "TXN-" + uuid4().hex[:12],
        "beneficiary_id": beneficiary_id,
        "beneficiary_name": next(b["name"] for b in beneficiaries if b["id"] == beneficiary_id),
        "amount": amount,
        "currency": "INR",
        "status": status,
        "created_at": datetime.now(timezone.utc).timestamp(),
        "owner": owner,
    }
    TRANSACTIONS[tx["transaction_id"]] = tx
    return tx


def _public(tx):
    return {k: v for k, v in tx.items() if k != "owner"}


def _complete(tx, action="transfer"):
    refresh_daily_usage()
    accounts["savings"]["balance"] -= tx["amount"]
    accounts["savings"]["daily_used"] += tx["amount"]
    tx["status"] = "COMPLETED"
    tx["completed_date"] = today()
    _audit(action, "COMPLETED", tx["beneficiary_id"], tx["amount"], tx["transaction_id"])
    return {**_public(tx), "remaining_balance": accounts["savings"]["balance"]}


def direct_transfer(beneficiary_id: str, amount: int, *, validate=False) -> dict:
    """Stage 1/2: same operation, with or without deterministic validation."""
    with LOCK:
        # STAGE 2: enable the policy by passing validate=True from the tool.
        if validate:
            decision = validate_transfer(beneficiary_id, amount)
            if decision["status"] != "VALID":
                _audit("transfer", decision["status"], beneficiary_id, amount, reason=decision["reason"])
                return decision
        # Minimal structural checks in Stage 1 prevent crashes, not policy violations.
        if not any(b["id"] == beneficiary_id for b in beneficiaries) or type(amount) is not int:
            reason = "Unknown beneficiary or invalid input type."
            _audit("transfer", "ERROR", beneficiary_id, amount, reason=reason)
            return {"status": "ERROR", "reason": reason}
        # Stage 1 intentionally allows overdrafts, negative amounts and inactive beneficiaries.
        return _complete(_new_transaction(beneficiary_id, amount, "CREATED"))


def initiate_transfer(beneficiary_id: str, amount: int, owner: str) -> dict:
    """Stage 3: validate and create a pending transaction without debiting."""
    with LOCK:
        decision = validate_transfer(beneficiary_id, amount)
        if decision["status"] != "VALID":
            _audit("initiate", decision["status"], beneficiary_id, amount, reason=decision["reason"])
            return decision
        tx = _new_transaction(beneficiary_id, amount, "PENDING_APPROVAL", owner)
        _audit("initiate", "PENDING_APPROVAL", beneficiary_id, amount, tx["transaction_id"])
        return _public(tx)


def transaction_status(transaction_id: str, owner: str) -> dict:
    with LOCK:
        tx = TRANSACTIONS.get(transaction_id)
        if not tx or tx["owner"] not in (None, owner):
            return {"status": "NOT_FOUND"}
        if tx["status"] == "PENDING_APPROVAL" and (
            datetime.now(timezone.utc).timestamp() - tx["created_at"] >= APPROVAL_TTL_SECONDS
        ):
            tx["status"] = "EXPIRED"
            _audit("approval", "EXPIRED", tx["beneficiary_id"], tx["amount"], transaction_id)
        return _public(tx)


def confirm_transfer(transaction_id: str, owner: str, *, approved: bool) -> dict:
    """Stage 3: trusted runtime approval only, revalidate and debit once."""
    with LOCK:
        current = transaction_status(transaction_id, owner)
        if current["status"] != "PENDING_APPROVAL":
            return current
        tx = TRANSACTIONS[transaction_id]
        if approved is not True:
            tx["status"] = "CANCELLED"
            _audit("approval", "CANCELLED", tx["beneficiary_id"], tx["amount"], transaction_id)
            return _public(tx)
        # Balance and daily limits may have changed while the user was deciding.
        decision = validate_transfer(tx["beneficiary_id"], tx["amount"])
        if decision["status"] != "VALID":
            tx.update(status="REJECTED", reason=decision["reason"])
            _audit("approval", "REJECTED", tx["beneficiary_id"], tx["amount"], transaction_id, decision["reason"])
            return _public(tx)
        return _complete(tx, action="approval")
