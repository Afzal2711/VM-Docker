import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from config import settings
from database.models import UserRole
from repositories import circular_repository, event_repository
from schemas.circular_api import EventOut
from services.auth import auth_service
from services.circulars.pipeline import TERMINAL_STAGES
from utils.logging_config import SECURITY_LOGGER, bind_user

logger = logging.getLogger(__name__)
security_logger = logging.getLogger(SECURITY_LOGGER)

router = APIRouter(tags=["circulars"])

# Browsers cannot set headers on a WebSocket, so the client sends its token as the second subprotocol:
# `new WebSocket(url, ["aegis.bearer", token])`. Unlike a query parameter, it never appears in access logs.
AUTH_SUBPROTOCOL = "aegis.bearer"


def _token(websocket: WebSocket) -> str | None:
    protocols = [item.strip() for item in websocket.headers.get("sec-websocket-protocol", "").split(",")]
    if len(protocols) == 2 and protocols[0] == AUTH_SUBPROTOCOL and protocols[1]:
        return protocols[1]
    return None


@router.websocket("/ws/circulars/{circular_id}")
async def circular_progress(websocket: WebSocket, circular_id: int):
    """Replays the stored progress events of a circular, then streams live ones until processing ends."""
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in settings.cors_origins:
        security_logger.warning("Progress socket for circular %s refused: origin %s is not allowed", circular_id, origin)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Origin not allowed")
        return
    token = _token(websocket)
    user = await auth_service.user_for_token(token) if token else None
    if user is None:
        security_logger.warning("Progress socket for circular %s refused: missing or invalid token", circular_id)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Sign in to continue.")
        return
    bind_user(user.id)
    circular = await circular_repository.get(circular_id)
    if circular is None or user.role == UserRole.ACTION_OWNER:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=f"Circular {circular_id} not found")
        return

    await websocket.accept(subprotocol=AUTH_SUBPROTOCOL)
    logger.info("User %s is following the progress of circular %s", user.id, circular_id)
    broker = websocket.app.state.progress_broker
    queue = broker.subscribe(circular_id)
    try:
        last_id = 0
        for event in await event_repository.list_for_circular(circular_id):
            await websocket.send_json({"circular_id": circular_id, **EventOut.model_validate(event).model_dump(mode="json")})
            last_id = event.id

        service = websocket.app.state.circular_service
        finished = not service.is_processing(circular_id)
        while not finished:
            event = await queue.get()
            if event["id"] <= last_id:
                continue
            await websocket.send_json(event)
            finished = event["stage"] in TERMINAL_STAGES
        await websocket.close()
    except WebSocketDisconnect:
        pass
    finally:
        broker.unsubscribe(circular_id, queue)
