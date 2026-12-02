"""Reads the company knowledge graph for the administrator's explorer: its schema, its nodes and their neighbours.

The data comes from whichever store NEO4J_FLAG selects. With Neo4j the schema is the one `db.schema.visualization`
reports; with SQLite it is derived from the stored nodes and relationships.
"""

from config import settings
from services.company_graph.access import open_graph

MAX_EXPLORE_NODES = 2000


def store_name() -> str:
    return "neo4j" if settings.neo4j_flag else "sqlite"


async def schema() -> dict:
    async with open_graph() as graph:
        data = await graph.schema_visualization()
    return {"store": store_name(), **data}


async def explore(limit: int) -> dict:
    async with open_graph() as graph:
        data = await graph.explore(min(max(limit, 1), MAX_EXPLORE_NODES))
    return {"store": store_name(), "truncated": data["total_nodes"] > len(data["nodes"]), **data}


async def node_detail(node_id: str) -> dict | None:
    async with open_graph() as graph:
        data = await graph.node_detail(node_id)
    return {"store": store_name(), **data} if data else None


async def all_nodes() -> list[dict]:
    """Every node of the graph (up to MAX_EXPLORE_NODES), for the knowledge-source pages."""
    async with open_graph() as graph:
        return (await graph.explore(MAX_EXPLORE_NODES))["nodes"]
