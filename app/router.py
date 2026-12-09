"""Custom FastAPI routes for inspecting the local banking demo."""
from fastapi import APIRouter
from .services import account_service, transfer_service

router = APIRouter(tags=["Banking demo"])


@router.get("/health")
def health() -> dict:
    """Check HTTP availability (does not call the LLM)."""
    return {"status": "ok", "mode": "mock"}


@router.get("/api/v1/banking/balance")
def get_balance() -> dict:
    """Read the mock balance without calling the LLM."""
    return account_service.get_balance()


@router.get("/api/v1/banking/beneficiaries")
def get_beneficiaries(name: str = "") -> dict:
    """List all beneficiaries, or search by partial name."""
    return account_service.find_beneficiaries(name)


@router.get("/api/v1/banking/audit-log")
def get_audit_log() -> dict:
    """Inspect transfer decisions in this local mock process."""
    return transfer_service.get_audit_log()
