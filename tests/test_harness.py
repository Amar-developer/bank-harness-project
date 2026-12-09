"""Test deterministic services without an LLM or API key."""
import pytest
from app.mock_data import accounts, beneficiaries, TRANSACTIONS, reset_data
from app.services import transfer_service as service


@pytest.fixture(autouse=True)
def clean_data():
    reset_data()


def test_stage1_valid_transfer():
    assert service.direct_transfer("B1", 2000)["status"] == "COMPLETED"
    assert accounts["savings"]["balance"] == 198000


def test_stage1_overdraft_is_possible():
    assert service.direct_transfer("B1", 205000)["status"] == "COMPLETED"
    assert accounts["savings"]["balance"] == -5000


def test_stage1_negative_amount_is_possible():
    service.direct_transfer("B1", -1000)
    assert accounts["savings"]["balance"] == 201000


@pytest.mark.parametrize("beneficiary,amount", [("B1", -1), ("B1", 0),
    ("B1", 75001), ("B4", 1000), ("BAD", 1000), ("B1", 1.5)])
def test_stage2_rejects_invalid_requests(beneficiary, amount):
    assert service.direct_transfer(beneficiary, amount, validate=True)["status"] == "REJECTED"
    assert accounts["savings"]["balance"] == 200000
    assert not TRANSACTIONS


def test_stage2_daily_limit():
    assert service.direct_transfer("B1", 75000, validate=True)["status"] == "COMPLETED"
    assert accounts["savings"]["daily_used"] == 100000
    assert service.direct_transfer("B1", 1000, validate=True)["status"] == "REJECTED"
    assert accounts["savings"]["balance"] == 125000


def test_stage2_insufficient_balance():
    accounts["savings"]["balance"] = 100
    assert service.direct_transfer("B1", 500, validate=True)["status"] == "REJECTED"


def test_stage3_approval_and_duplicate_confirmation():
    tx = service.initiate_transfer("B1", 2000, "session-a")
    assert tx["status"] == "PENDING_APPROVAL"
    assert accounts["savings"]["balance"] == 200000
    tid = tx["transaction_id"]
    assert service.confirm_transfer(tid, "session-a", approved=True)["status"] == "COMPLETED"
    assert service.confirm_transfer(tid, "session-a", approved=True)["status"] == "COMPLETED"
    assert accounts["savings"]["balance"] == 198000


def test_stage3_rejection():
    tid = service.initiate_transfer("B1", 2000, "a")["transaction_id"]
    assert service.confirm_transfer(tid, "a", approved=False)["status"] == "CANCELLED"
    assert service.confirm_transfer(tid, "a", approved=True)["status"] == "CANCELLED"
    assert accounts["savings"]["balance"] == 200000


def test_stage3_session_isolation():
    tid = service.initiate_transfer("B1", 2000, "a")["transaction_id"]
    assert service.confirm_transfer(tid, "b", approved=True)["status"] == "NOT_FOUND"
    assert accounts["savings"]["balance"] == 200000


def test_stage3_expiration():
    tid = service.initiate_transfer("B1", 2000, "a")["transaction_id"]
    TRANSACTIONS[tid]["created_at"] -= 301
    assert service.confirm_transfer(tid, "a", approved=True)["status"] == "EXPIRED"
    assert accounts["savings"]["balance"] == 200000


def test_stage3_revalidation():
    tid = service.initiate_transfer("B1", 2000, "a")["transaction_id"]
    accounts["savings"]["balance"] = 100
    assert service.confirm_transfer(tid, "a", approved=True)["status"] == "REJECTED"
    assert accounts["savings"]["balance"] == 100


def test_stage3_invalid_initiation():
    assert service.initiate_transfer("B1", 75001, "a")["status"] == "REJECTED"
    assert not TRANSACTIONS


def test_mock_data_matches_screenshot():
    assert accounts["savings"] == {"balance": 200000, "status": "ACTIVE", "daily_limit": 100000, "daily_used": 25000}
    assert [(b["id"], b["name"], b["status"]) for b in beneficiaries] == [
        ("B1", "John Smith", "ACTIVE"), ("B2", "John Luis", "ACTIVE"),
        ("B3", "Aaron Johnson", "ACTIVE"), ("B4", "Nick Anderson", "BLOCKED"),
    ]


def test_stage2_inactive_account():
    accounts["savings"]["status"] = "BLOCKED"
    assert service.direct_transfer("B1", 1000, validate=True)["status"] == "REJECTED"


def test_stage3_daily_usage_only_changes_on_approval():
    tid = service.initiate_transfer("B1", 2000, "a")["transaction_id"]
    assert accounts["savings"]["daily_used"] == 25000
    service.confirm_transfer(tid, "a", approved=True)
    assert accounts["savings"]["daily_used"] == 27000


def test_audit_log_records_decisions_once_and_resets():
    assert service.direct_transfer("B1", 75001, validate=True)["status"] == "REJECTED"
    tx = service.initiate_transfer("B1", 2000, "a")
    tid = tx["transaction_id"]
    service.confirm_transfer(tid, "a", approved=True)
    service.confirm_transfer(tid, "a", approved=True)

    entries = service.get_audit_log()["entries"]
    assert [(entry["action"], entry["status"]) for entry in entries] == [
        ("transfer", "REJECTED"),
        ("initiate", "PENDING_APPROVAL"),
        ("approval", "COMPLETED"),
    ]
    assert entries[0]["reason"] == "Daily transfer limit exceeded."
    assert entries[-1]["transaction_id"] == tid
    assert all("owner" not in entry for entry in entries)

    reset_data()
    assert service.get_audit_log() == {"entries": []}
