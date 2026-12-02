"""Opens the company graph store selected by NEO4J_FLAG: Neo4j when true, SQLite when false."""

from contextlib import asynccontextmanager

from config import settings
from database.neo4j_client import get_session
from services.company_graph.neo4j_graph import Neo4jGraph
from services.company_graph.sqlite_graph import SqliteGraph


@asynccontextmanager
async def open_graph():
    if settings.neo4j_flag:
        async with get_session() as session:
            yield Neo4jGraph(session)
    else:
        yield SqliteGraph()
