import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from config import settings
from database.models import UserRole
from database.neo4j_client import Neo4jError, ServiceUnavailable
from routers.auth_dependencies import current_user, require_roles
from services.auth.user_seed import sync_owners
from services import graph_explorer_service
from services.company_doc_extractor import ExtractionError, extract_company_graph
from services.graph_file_service import load_graph, load_schema, save_graph
from services.graph_ingestion_service import GraphValidationError, get_graph_summary, ingest_graph
from utils.logging_config import SECURITY_LOGGER

logger = logging.getLogger(__name__)
security_logger = logging.getLogger(SECURITY_LOGGER)

router = APIRouter(prefix="/api/graph", tags=["graph"], dependencies=[Depends(current_user)])
admin_only = [Depends(require_roles(UserRole.ADMINISTRATOR))]

GRAPH_UNAVAILABLE = "The company graph store is not reachable right now."


@router.post("/extract", dependencies=admin_only)
async def extract_graph_from_documents():
    for path in (settings.handbook_pdf_path, settings.control_register_path):
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"Source document not found: {path.name}")
    try:
        graph = extract_company_graph(settings.handbook_pdf_path, settings.control_register_path)
    except ExtractionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    save_graph(graph, settings.extracted_graph_path)
    logger.info(
        "Company graph extracted: %d nodes, %d relationships", len(graph["nodes"]), len(graph["relationships"])
    )
    return {
        "output": settings.extracted_graph_name,
        "source_documents": graph["metadata"]["source_documents"],
        "nodes": len(graph["nodes"]),
        "relationships": len(graph["relationships"]),
    }


@router.post("/ingest", dependencies=admin_only)
async def ingest_extracted_graph(
    reset: bool = Query(False, description="Delete all nodes in the database before ingesting"),
    embed: bool = Query(True, description="Compute embeddings using the configured local or Gemini embedding model"),
):
    if not settings.extracted_graph_path.exists():
        raise HTTPException(status_code=404, detail="Extracted graph not found; call POST /api/graph/extract first")

    graph = load_graph(settings.extracted_graph_path)
    schema = load_schema(settings.graph_schema_path)
    try:
        summary = await ingest_graph(graph, schema, reset=reset, embed=embed)
        summary["owners_added"] = await sync_owners(graph)
        security_logger.warning("Company graph re-ingested (reset=%s, embed=%s): %s", reset, embed, summary)
        return summary
    except GraphValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors) from error
    except ServiceUnavailable as error:
        logger.warning("Graph ingest could not reach Neo4j: %s", error)
        raise HTTPException(status_code=503, detail=GRAPH_UNAVAILABLE) from error
    except Neo4jError as error:
        logger.error("Graph ingest failed in Neo4j: %s", error.message)
        raise HTTPException(status_code=502, detail="The company graph store rejected the update.") from error


@router.get("/summary")
async def graph_summary():
    try:
        return await get_graph_summary()
    except ServiceUnavailable as error:
        logger.warning("Graph summary could not reach Neo4j: %s", error)
        raise HTTPException(status_code=503, detail=GRAPH_UNAVAILABLE) from error


async def _read_graph(read):
    try:
        return await read()
    except ServiceUnavailable as error:
        logger.warning("The graph explorer could not reach Neo4j: %s", error)
        raise HTTPException(status_code=503, detail=GRAPH_UNAVAILABLE) from error
    except Neo4jError as error:
        logger.error("The graph explorer query failed in Neo4j: %s", error.message)
        raise HTTPException(status_code=502, detail="The company graph store could not answer the query.") from error


@router.get("/schema", dependencies=admin_only)
async def graph_schema():
    """The graph's node labels and relationship types (Neo4j's db.schema.visualization), with counts."""
    return await _read_graph(graph_explorer_service.schema)


@router.get("/explore", dependencies=admin_only)
async def explore_graph(limit: int = Query(500, ge=1, le=graph_explorer_service.MAX_EXPLORE_NODES)):
    """The nodes of the knowledge graph with every property except embeddings, and the relationships among them."""
    return await _read_graph(lambda: graph_explorer_service.explore(limit))


@router.get("/nodes/{node_id}", dependencies=admin_only)
async def graph_node(node_id: str):
    """One node with its properties and every directly connected node."""
    detail = await _read_graph(lambda: graph_explorer_service.node_detail(node_id))
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Graph node {node_id} not found")
    return detail
