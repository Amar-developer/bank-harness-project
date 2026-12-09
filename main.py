"""FastAPI entry point. Run: uvicorn main:app --reload"""
from pathlib import Path
from dotenv import load_dotenv
from google.adk.cli.fast_api import get_fast_api_app
from app.router import router

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / "app" / ".env")

# ADK exposes sessions, /run and /run_sse as FastAPI routes.
# In-memory sessions support Stage 3 human confirmation.
app = get_fast_api_app(
    agents_dir=str(BASE_DIR),
    session_service_uri="memory://",
    web=True,
)

app.title = "Banking Agent Harness API"
app.include_router(router)
