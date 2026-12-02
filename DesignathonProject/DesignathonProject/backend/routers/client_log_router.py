"""Receives errors from the browser app so frontend failures land in logs/frontend.log next to the server logs."""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from config import settings
from utils.logging_config import FRONTEND_LOGGER, sanitize
from utils.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/api/client-logs", tags=["logging"])
frontend_logger = logging.getLogger(FRONTEND_LOGGER)

# Reports are accepted before sign-in (the login page can fail too), so they are capped per client address.
reports = SlidingWindowLimiter(settings.client_logs_per_minute, 60)

LEVELS = {"error": logging.ERROR, "warning": logging.WARNING, "info": logging.INFO}


class ClientLogIn(BaseModel):
    level: Literal["error", "warning", "info"] = "error"
    message: str = Field(..., min_length=1, max_length=2000)
    source: str | None = Field(None, max_length=300, description="Page path or component where it happened")
    stack: str | None = Field(None, max_length=4000)


@router.post("", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def report(entry: ClientLogIn, request: Request) -> Response:
    address = request.client.host if request.client else "unknown"
    if not reports.allow(address):
        raise HTTPException(status_code=429, detail="Too many error reports.")
    frontend_logger.log(
        LEVELS[entry.level],
        "%s | source=%s | ip=%s | ua=%s%s",
        sanitize(entry.message),
        sanitize(entry.source or "-", 300),
        address,
        sanitize(request.headers.get("user-agent", "-"), 200),
        f" | stack={sanitize(entry.stack, 4000)}" if entry.stack else "",
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
