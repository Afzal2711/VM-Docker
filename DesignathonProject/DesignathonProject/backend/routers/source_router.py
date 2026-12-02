"""The company documents behind the knowledge graph: what was indexed from them, and the documents themselves."""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from database.models import UserRole
from database.neo4j_client import Neo4jError, ServiceUnavailable
from routers.auth_dependencies import require_roles
from services import knowledge_sources
from services.knowledge_sources import UnknownSourceError

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/sources", tags=["knowledge sources"], dependencies=[Depends(require_roles(UserRole.ADMINISTRATOR))]
)

GRAPH_UNAVAILABLE = "The company graph store is not reachable right now."


async def _guarded(call):
    try:
        return await call()
    except UnknownSourceError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ServiceUnavailable as error:
        logger.warning("Knowledge sources could not reach Neo4j: %s", error)
        raise HTTPException(status_code=503, detail=GRAPH_UNAVAILABLE) from error
    except Neo4jError as error:
        logger.error("Knowledge source query failed in Neo4j: %s", error.message)
        raise HTTPException(status_code=502, detail="The company graph store could not answer the query.") from error


@router.get("")
async def list_sources():
    return await _guarded(knowledge_sources.list_sources)


@router.get("/{source_id}/chunks")
async def source_chunks(source_id: str):
    """Every chunk indexed from the source: its text, the text that was embedded and its stored properties."""
    return await _guarded(lambda: knowledge_sources.source_chunks(source_id))


@router.get("/{source_id}/document")
async def source_document(source_id: str):
    """The whole source document as text: each PDF page, or each worksheet."""
    return await _guarded(lambda: asyncio.to_thread(knowledge_sources.source_document, source_id))


@router.get("/{source_id}/file")
async def source_file(source_id: str):
    """The original file."""
    path = await _guarded(lambda: asyncio.to_thread(knowledge_sources.source_file, source_id))
    return FileResponse(path, filename=path.name)
