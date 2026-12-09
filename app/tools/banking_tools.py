"""Functions exposed to the LLM as Google ADK tools."""
from uuid import uuid4
from google.adk.tools import ToolContext
from ..services.account_service import get_balance, find_beneficiaries
from ..services import transfer_service


def _owner(tool_context: ToolContext) -> str:
    # Unprefixed ADK state is session-scoped. The model cannot supply this value.
    owner = tool_context.state.get("banking_demo_owner")
    if not owner:
        owner = uuid4().hex
        tool_context.state["banking_demo_owner"] = owner
    return owner


def get_transaction_status(transaction_id: str, tool_context: ToolContext) -> dict:
    """Look up the status of a mock transaction by ID."""
    return transfer_service.transaction_status(transaction_id, _owner(tool_context))


# STAGE 1 AND 2: same tool name, different execution policy.
def build_transfer_tool(validate: bool = False):
    def transfer_money(beneficiary_id: str, amount: int) -> dict:
        """Transfer a whole rupee amount to a registered beneficiary ID."""
        return transfer_service.direct_transfer(beneficiary_id, amount, validate=validate)
    return transfer_money


# STAGE 3: these tools are not registered until Stage 3 is enabled in agent.py.
def initiate_transfer(beneficiary_id: str, amount: int, tool_context: ToolContext) -> dict:
    """Create a pending transfer for an amount in INR. Does not debit the account."""
    return transfer_service.initiate_transfer(beneficiary_id, amount, _owner(tool_context))


def confirm_transfer(transaction_id: str, tool_context: ToolContext) -> dict:
    """Request human approval for a pending transfer and execute only if approved."""
    owner = _owner(tool_context)
    tx = transfer_service.transaction_status(transaction_id, owner)
    if tx["status"] != "PENDING_APPROVAL":
        return tx

    # Approval comes from ADK's human confirmation UI, not an LLM tool argument.
    confirmation = tool_context.tool_confirmation
    if confirmation is None:
        tool_context.request_confirmation(hint=(
            f"Approve transfer of INR {tx['amount']} to {tx['beneficiary_name']} "
            f"({tx['beneficiary_id']})? Transaction: {transaction_id}."
        ))
        return {"status": "AWAITING_HUMAN_APPROVAL", "transaction_id": transaction_id}

    return transfer_service.confirm_transfer(
        transaction_id, owner, approved=confirmation.confirmed is True
    )
