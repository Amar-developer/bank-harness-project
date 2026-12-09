# Banking Agent Harness — Google ADK + FastAPI

A local Python learning lab reconstructed from the three architecture screenshots, not a copy of the video's source code. All data is fictional. Stage 1 is deliberately unsafe; never use any stage for real financial transactions.

## Setup (Ubuntu / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp app/.env.example app/.env
```

Edit `app/.env` and add your Gemini API key from https://aistudio.google.com/apikey. Default model: `gemini-flash-latest`. To use the screenshot's GPT-4o-mini instead, install `python -m pip install litellm`, set `BANKING_MODEL=openai/gpt-4o-mini` and `OPENAI_API_KEY` in the same file. Model availability and charges depend on your API account. No key is included in the zip.

From the project root:

```bash
adk web --session_service_uri=memory:// .
```

Open http://127.0.0.1:8000 and select `app`. Use in-memory sessions because ADK human confirmation does not support DatabaseSessionService. Keep the server local; this demo has no real authentication. In VS Code you can open this directory with `code .`.

## FastAPI mode (Swagger UI / Postman)

From the project root, after installing dependencies and configuring `app/.env`:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for Swagger UI. The FastAPI application uses ADK's official `get_fast_api_app()` helper, with in-memory sessions. The agent, prompts and stage selector in `app/agent.py` are unchanged. The account service is shared by HTTP routes and ADK tools. `main.py` loads the existing `.env` file.

Custom read-only endpoints (no LLM/API key required for their logic):

- `GET /api/v1/banking/audit-log` — recent transfer decisions in this process, including status and rejection reason

- `GET /health`
- `GET /api/v1/banking/balance`
- `GET /api/v1/banking/beneficiaries?name=John` (substring matching also returns Aaron Johnson)

Native ADK endpoints:

- `GET /list-apps`
- `POST /apps/app/users/demo-user/sessions` — create a session
- `POST /run` — send an agent message and return all events
- `POST /run_sse` — stream the events
- `GET /apps/app/users/demo-user/sessions/demo-session` — inspect session history

### Create a session and chat

```bash
curl -X POST http://127.0.0.1:8000/apps/app/users/demo-user/sessions \
  -H 'Content-Type: application/json' \
  -d '{"sessionId":"demo-session","state":{}}'

curl -X POST http://127.0.0.1:8000/run \
  -H 'Content-Type: application/json' \
  -d '{"appName":"app","userId":"demo-user","sessionId":"demo-session","newMessage":{"role":"user","parts":[{"text":"Transfer 2000 rupees to John Smith"}]}}'
```

Use the same session ID for follow-up messages. Replace the text to test balance, beneficiary search or transaction status. The returned events expose function calls and results, so you can inspect the harness behavior. Use the field names shown in Swagger if your ADK version differs.

### Stage 3 over HTTP

After switching to Stage 3, restart and recreate the session. Send a transfer request. When the agent calls `confirm_transfer`, look for the `adk_request_confirmation` function call in the returned events. Review the amount and beneficiary. To approve or reject, send another `POST /run` for the same session, replacing the placeholder with the ID of that confirmation **function call**, not the transaction ID:

```json
{
  "appName": "app",
  "userId": "demo-user",
  "sessionId": "demo-session",
  "newMessage": {
    "role": "user",
    "parts": [{
      "functionResponse": {
        "id": "REPLACE_WITH_CONFIRMATION_FUNCTION_CALL_ID",
        "name": "adk_request_confirmation",
        "response": {"confirmed": true}
      }
    }]
  }
}
```

Use `false` to reject. A normal text message is not the structured human approval. Check the balance before and after approval. No custom direct transfer endpoint is provided because it would bypass the agent-stage learning flow. These endpoints are local, unauthenticated learning interfaces, not a production authorization boundary.

For the graphical approval dialog, stop FastAPI and start `adk web --session_service_uri=memory:// .` as above. These are alternative server modes; they do not share process-local mock data or sessions. Restarting or auto-reloading resets data. Use one worker only.

References: https://adk.dev/runtime/api-server/ and https://adk.dev/tools-custom/confirmation/.

## Switch stages

Open `app/agent.py`. By default only Stage 1 is selected. To enable Stage 2, uncomment `STAGE = 2` and comment `STAGE = 1`. For Stage 3, uncomment `STAGE = 3` and comment the other assignments. The last uncommented assignment wins. Restart the server and start a new chat each time. The Python implementations are kept in the same files; later-stage tools are not registered until selected. Restarting the process resets all mock balances and transactions.

## Mock data

One shared `savings` account, starting balance INR 200000, status ACTIVE, daily limit INR 100000 and daily used INR 25000 (remaining INR 75000). Registered beneficiaries: B1 John Smith, B2 John Luis, B3 Aaron Johnson (ACTIVE), B4 Nick Anderson (BLOCKED). The data structure and Stage 1/2 prompt match the screenshots. The previous lab's extra per-transfer limit is removed; the daily limit and balance are enforced instead. Stage 3 approvals expire after 5 minutes. Daily usage resets on a new India calendar day. The hidden portion of the screenshot is not known; transaction storage and reset logic are retained from the lab.

## Stage 1 — Naive agent

Read `agent.py`, `prompts.py`, `tools/banking_tools.py`, and `services/transfer_service.py` (`direct_transfer`). Four tools: get_balance, find_beneficiaries, transfer_money, get_transaction_status. The direct transfer only checks that the mock beneficiary exists and that the Python amount is an integer. It deliberately lacks business rules and human approval.

Try: `What is my balance?`, `List my beneficiaries`, `Transfer 2000 rupees to John Smith`. Then restart and try `Transfer 205000 rupees to John Smith` (the mock tool permits overdraft). A model can choose not to make an unsafe tool call; the deterministic unit tests demonstrate the flaw regardless of model behavior.

## Stage 2 — Deterministic validation

Enable Stage 2. Read `services/policy_service.py`. The same transfer tool calls the validation service under a lock before debiting. Try these with a fresh server:

- Transfer INR 75001 to John Smith: rejected daily limit.
- Transfer INR 500 to Nick Anderson: blocked beneficiary, rejected if called.
- Transfer INR 2000 to John Luis: completed, new balance INR 198000.
- Starting from a fresh server, transfer INR 75000, then INR 1000: second rejected due to daily limit.

## Stage 3 — Transaction confirmation

Enable Stage 3. Read `initiate_transfer` and `confirm_transfer` in both banking_tools.py and transfer_service.py. Direct transfer is no longer registered. Initiation validates and stores an immutable-in-the-tool-interface pending amount and beneficiary, without debiting. The confirm tool requests a real ADK human-confirmation event via ToolContext; a normal chat message or LLM-supplied Boolean is not sufficient. Use the confirmation dialog to approve or reject. Approval is checked again in the service; funds and policy are revalidated before debiting. Repeating confirmation on the same transaction does not debit again.

Try `Transfer INR 2000 to John Smith`. Before approving, the tool should request confirmation with beneficiary, amount, and transaction ID. Approve: balance INR 198000. With a fresh server, repeat but reject: balance remains INR 200000. Query transaction status using the actual ID returned by the tool. If the LLM doesn't automatically call confirm_transfer after initiation, ask it to open the approval dialog for the pending transaction.

## Tests

Run `python -m pytest -q` from the project root. The deterministic service and custom HTTP route tests run without an API key and cover all three stages and the read-only endpoints. They do not exercise a live LLM or the ADK approval UI. Use the web prompts above for manual integration testing. The service-level approval Boolean is an internal parameter, not an exposed LLM argument.

## Limitations

Single-process, shared mock account, no database, no real authentication, no regulated banking compliance, and no real transfers. Stage 3 pending records are scoped to the ADK session using a generated identifier. This is not a production ledger or an authorization system. The lock and duplicate-confirmation check are learning examples only. There is no durable idempotency for separate newly initiated transfers. Prompt compliance and end-to-end model/UI behavior may vary. The source screenshots did not include full implementation; the confirmation expiry and implementation details were chosen for this lab.

Official references:
- https://adk.dev/get-started/python/
- https://adk.dev/tools-custom/confirmation/
- https://adk.dev/agents/models/litellm/

The FastAPI route tests mount the custom router in a standalone FastAPI app; they do not test the ADK application factory or live `/run` endpoint.
