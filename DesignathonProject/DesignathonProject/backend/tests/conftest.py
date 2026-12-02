"""Shared test setup.

The environment is fixed before any application module is imported, because `config.settings` is read once at
import time: a throwaway SQLite file and upload folders, a known signing secret and seed password, the SQLite graph
store instead of Neo4j, and no LLM key. The API tests run the real routers and middleware against that database,
with the heavy services (embedding model, LLM pipeline, assistant agent) replaced by small fakes.
"""

import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_ROOT = Path(tempfile.mkdtemp(prefix="aegis-tests-"))

os.environ.update({
    "SQLITE_PATH": str(TEST_ROOT / "test.sqlite3"),
    "UPLOADS_DIR": str(TEST_ROOT / "uploads"),
    "EXTRACTED_DIR": str(TEST_ROOT / "extracted"),
    "AUTH_SECRET": "test-secret-not-for-production",
    "SEED_USER_PASSWORD": "Test-Passw0rd!",
    "NEO4J_FLAG": "false",
    "GEMINI_API_KEY": "",
    "CORS_ORIGINS": "http://localhost:5173",
    "ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
    "ENABLE_API_DOCS": "false",
    "MAX_UPLOAD_MB": "1",
    "LOGIN_MAX_FAILURES": "3",
    "ASSISTANT_PER_MINUTE": "2",
    "CLIENT_LOGS_PER_MINUTE": "3",
    "LOG_DIR": str(TEST_ROOT / "logs"),
    "LOG_TO_CONSOLE": "false",
    "CIRCULAR_MONITOR_ENABLED": "false",
})
sys.path.insert(0, str(BACKEND_DIR))

import pytest  # noqa: E402

OFFICER_EMAIL = "ananya.rao@arthveda.in"
ADMIN_EMAIL = "admin@aegis.ai"
PASSWORD = os.environ["SEED_USER_PASSWORD"]
PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
LOG_DIR = TEST_ROOT / "logs"


def read_log(name: str) -> str:
    path = LOG_DIR / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


def wait_until(condition, timeout: float = 2.0) -> bool:
    """Polls `condition` while background tasks started by a request finish on the app's event loop."""
    import time

    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.02)
    return True


class FakePipeline:
    """Stands in for the LLM pipeline: processing a circular finishes immediately."""

    def __init__(self):
        self.runs: list[int] = []

    async def run(self, circular_id: int) -> None:
        self.runs.append(circular_id)


class FakeAssistant:
    """Records who asked what instead of calling the retrieval agent and the LLM."""

    def __init__(self):
        self.asked: list[tuple[str, str | None]] = []

    async def ask(
        self,
        question: str,
        asked_by: str | None = None,
        role=None,
        email: str | None = None,
    ):
        from datetime import datetime, timezone

        self.asked.append((question, asked_by))
        return {
            "id": len(self.asked), "question": question, "answer": "Not covered.", "verdict": "unclear",
            "grounded": False, "citations": [], "sources": [], "follow_up": None, "validation_notes": [],
            "asked_by": asked_by, "created_at": datetime.now(timezone.utc),
        }

    async def history(self, limit: int, asked_by: str | None = None):
        return []


@pytest.fixture(scope="session")
def app():
    from contextlib import asynccontextmanager

    from fastapi import FastAPI

    from database import close_db, init_db
    from main import configure
    from services.auth.user_seed import seed_users
    from services.circulars.circular_service import CircularService
    from services.progress_broker import ProgressBroker
    from services.task_registry import TaskRegistry

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await init_db()
        await seed_users()
        app.state.progress_broker = ProgressBroker()
        app.state.tasks = TaskRegistry()
        app.state.pipeline = FakePipeline()
        app.state.circular_service = CircularService(app.state.pipeline, app.state.tasks)
        app.state.assistant_service = FakeAssistant()
        try:
            yield
        finally:
            await app.state.tasks.shutdown()
            await close_db()

    return configure(FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None))


@pytest.fixture(scope="session")
def client(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


def _login(client, email: str) -> dict:
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture(scope="session")
def officer(client) -> dict:
    return _login(client, OFFICER_EMAIL)


@pytest.fixture(scope="session")
def admin(client) -> dict:
    return _login(client, ADMIN_EMAIL)


@pytest.fixture(autouse=True)
def reset_rate_limits():
    from routers import assistant_router, auth_router, client_log_router

    for limiter in (
        auth_router.account_failures, auth_router.address_failures, assistant_router.questions, client_log_router.reports,
    ):
        limiter._events.clear()
    yield
