"""Test the custom HTTP routes without an API key or ADK runtime."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.router import router
from app.mock_data import reset_data
from app.services.transfer_service import direct_transfer
from app.services.transfer_service import get_audit_log

app = FastAPI()
app.include_router(router)
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_data():
    reset_data()
    yield
    reset_data()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "mock"}


def test_balance():
    response = client.get("/api/v1/banking/balance")
    assert response.status_code == 200
    assert response.json()["balance"] == 200000
    assert response.json()["daily_used"] == 25000


def test_beneficiaries():
    response = client.get("/api/v1/banking/beneficiaries")
    assert len(response.json()["beneficiaries"]) == 4


def test_beneficiary_search():
    response = client.get("/api/v1/banking/beneficiaries", params={"name": "john"})
    assert [b["id"] for b in response.json()["beneficiaries"]] == ["B1", "B2", "B3"]


def test_http_balance_reflects_transfer():
    direct_transfer("B1", 2000, validate=True)
    assert client.get("/api/v1/banking/balance").json()["balance"] == 198000


def test_no_direct_transfer_endpoint():
    assert client.post("/api/v1/banking/transfer").status_code == 404


def test_audit_log_route():
    direct_transfer("B1", 2000, validate=True)
    assert client.get("/api/v1/banking/audit-log").json() == get_audit_log()
