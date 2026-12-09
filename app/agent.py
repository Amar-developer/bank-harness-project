"""ADK entry point. Switch stages here, then restart adk web."""

import os

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm

from .prompts import (
    STAGE_1_PROMPT,
    STAGE_2_PROMPT,
    STAGE_3_PROMPT,
)

from .tools.banking_tools import (
    get_balance,
    find_beneficiaries,
    get_transaction_status,
    build_transfer_tool,
    initiate_transfer,
    confirm_transfer,
)


# ---------- Stage 1: Naive Agent ----------
STAGE = 1

# ---------- Stage 2: Deterministic Validation ----------
# STAGE = 2

# ---------- Stage 3: Human Approval + Validation ----------
# STAGE = 3


# Common banking tools
common_tools = [
    get_balance,
    find_beneficiaries,
    get_transaction_status,
]


# Harness stage configuration
if STAGE == 1:
    tools = common_tools + [
        build_transfer_tool(validate=False)
    ]
    instruction = STAGE_1_PROMPT

elif STAGE == 2:
    tools = common_tools + [
        build_transfer_tool(validate=True)
    ]
    instruction = STAGE_2_PROMPT

elif STAGE == 3:
    tools = common_tools + [
        initiate_transfer,
        confirm_transfer,
    ]
    instruction = STAGE_3_PROMPT

else:
    raise ValueError("Choose stage 1, 2 or 3")


# OpenAI LLM configuration
model = LiteLlm(
    model=os.getenv("BANKING_MODEL", "openai/gpt-6-luna"),
    reasoning_effort="none",
)


# Google ADK Agent
root_agent = Agent(
    name="banking_agent",
    model=model,
    description=f"Mock banking agent — harness stage {STAGE}",
    instruction=instruction,
    tools=tools,
)