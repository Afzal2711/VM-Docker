import asyncio
import logging
import os
import threading
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from config import settings
from database import close_db, init_db
from database.neo4j_client import close_driver
from repositories import circular_repository
from routers.action_plan_router import router as action_plan_router
from routers.action_router import router as action_router
from routers.assistant_router import router as assistant_router
from routers.audit_router import router as audit_router
from routers.auth_router import router as auth_router
from routers.circular_router import router as circular_router
from routers.circular_ws_router import router as circular_ws_router
from routers.client_log_router import router as client_log_router
from routers.finding_router import router as finding_router
from routers.gap_router import router as gap_router
from routers.graph_router import router as graph_router
from routers.source_router import router as source_router
from routers.owner_router import router as owner_router
from services.action_plans.owner_backfill import assign_unowned_actions
from services.assistant.assistant_service import AssistantService
from services.auth.user_seed import seed_users
from services.circulars.circular_service import CircularService
from services.circulars.pipeline import CircularPipeline
from services.graph_ingestion_service import ingest_if_empty
from services.progress_broker import ProgressBroker
from services.task_registry import TaskRegistry
from utils.embedding_model import get_embedding_model
from utils.http_security import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from utils.llm import get_llm
from utils.logging_config import setup_logging
from utils.request_logging import RequestLoggingMiddleware

setup_logging(
    settings.log_dir,
    level=settings.log_level,
    log_format=settings.log_format,
    max_mb=settings.log_max_mb,
    backups=settings.log_backups,
    console=settings.log_to_console,
)

logger = logging.getLogger(__name__)

DEFAULT_SEED_PASSWORD = "aegis-access"


def _warn_about_insecure_settings() -> None:
    if settings.seed_user_password == DEFAULT_SEED_PASSWORD:
        logger.warning("SEED_USER_PASSWORD is the public demo default; set your own before exposing this server")
    if settings.enable_docs:
        logger.warning("Interactive API docs are enabled (ENABLE_API_DOCS); switch them off in production")
    if "*" in settings.cors_origins:
        logger.warning("CORS_ORIGINS allows every origin; list the frontend URL instead")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Aegis AI API starting (graph store: %s, logs: %s, level %s)",
        "Neo4j" if settings.neo4j_flag else "SQLite",
        settings.log_dir,
        settings.log_level,
    )
    _warn_about_insecure_settings()
    await init_db()
    await seed_users()
    interrupted = await circular_repository.mark_interrupted()
    if interrupted:
        logger.warning("Marked %s circular(s) interrupted by the last shutdown as failed", interrupted)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    settings.extracted_dir.mkdir(parents=True, exist_ok=True)

    app.state.embedder = get_embedding_model()
    await app.state.embedder.warmup()
    try:
        loaded = await ingest_if_empty()
        if loaded:
            logger.info("Company graph was empty; loaded %s nodes from %s", loaded["total_nodes"], settings.extracted_graph_name)
    except Exception as error:
        logger.warning("Company graph could not be loaded at startup: %s", error)
    app.state.llm = get_llm()
    if not app.state.llm.available:
        logger.warning("GEMINI_API_KEY is not set; LLM features are disabled")
    if settings.use_cloud_embed and not settings.gemini_api_key:
        logger.warning("USE_CLOUD_EMBED is enabled but GEMINI_API_KEY is not set; embedding requests will fail")
    logger.info("Embedding model and LLM client (%s) ready", app.state.llm.model)

    monitor_stop_event = None
    monitor_thread = None
    if settings.circular_monitor_enabled:
        from services.automation.rbi_circular_monitor import poll_after_sebi
        from services.automation.sebi_circular_monitor import POLL_INTERVAL_SECONDS, run_monitor

        monitor_stop_event = threading.Event()
        monitor_thread = threading.Thread(
            target=run_monitor,
            args=(monitor_stop_event,),
            kwargs={"headless": settings.circular_monitor_headless, "after_poll": poll_after_sebi},
            name="sebi-rbi-circular-monitor",
            daemon=True,
        )
        monitor_thread.start()
        logger.info(
            "SEBI circular monitor started in the background; RBI runs immediately "
            "after each SEBI check (SEBI interval: %d seconds)",
            POLL_INTERVAL_SECONDS,
        )
    else:
        logger.info("SEBI/RBI circular monitors are off; set CIRCULAR_MONITOR_ENABLED=true in backend/.env to run them")

    app.state.progress_broker = ProgressBroker()
    app.state.tasks = TaskRegistry()
    app.state.tasks.start("owner-backfill", assign_unowned_actions(app.state.llm))
    pipeline = CircularPipeline(app.state.llm, app.state.embedder, app.state.progress_broker.publish)
    app.state.circular_service = CircularService(pipeline, app.state.tasks)
    app.state.assistant_service = AssistantService(app.state.llm, app.state.embedder)
    logger.info("Aegis AI API ready")
    try:
        yield
    finally:
        logger.info("Aegis AI API shutting down")
        if monitor_stop_event is not None:
            monitor_stop_event.set()
        if monitor_thread is not None and monitor_thread.is_alive():
            await asyncio.to_thread(monitor_thread.join, 75)
            if monitor_thread.is_alive():
                logger.warning("SEBI/RBI circular monitors did not stop before shutdown")
        await app.state.tasks.shutdown()
        await app.state.embedder.aclose()
        await app.state.llm.aclose()
        await close_driver()
        await close_db()
        logger.info("Aegis AI API stopped")


def configure(app: FastAPI) -> FastAPI:
    """Adds the middleware, error handling and routes shared by the server and the test suite."""

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception) -> JSONResponse:
        # Details stay in the server log; the client never sees stack traces or internal messages.
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server."})

    @app.get("/api/health", tags=["health"], include_in_schema=False)
    async def health() -> dict:
        return {"status": "ok"}

    # Starlette runs the last-added middleware first: request logging sees every request (including refused ones),
    # headers wrap every response, then host and CORS checks, then the size cap before any body is read, then
    # compression.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=(settings.max_upload_mb + 1) * 1024 * 1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition", "Retry-After", "X-Request-ID"],
        max_age=600,
    )
    if "*" not in settings.allowed_hosts:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)

    for router in (
        auth_router, graph_router, circular_router, gap_router, action_plan_router, finding_router, action_router,
        owner_router, audit_router, assistant_router, circular_ws_router, client_log_router, source_router,
    ):
        app.include_router(router)
    return app


docs = {} if settings.enable_docs else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = configure(FastAPI(title="Aegis AI API", description="Regulatory change and compliance copilot", lifespan=lifespan, **docs))


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        server_header=False,
        log_config=None,
        proxy_headers=True,
        forwarded_allow_ips=os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1"),
    )
