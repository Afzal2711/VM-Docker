"""Loads the extracted company graph JSON into Neo4j (NEO4J_FLAG=true) or into SQLite (NEO4J_FLAG=false).

Run from the backend folder: python -m scripts.ingest_graph [--reset] [--no-embed]
"""

import argparse
import asyncio
import json

from config import settings
from database import close_db, init_db
from database.neo4j_client import close_driver
from services.graph_file_service import load_graph, load_schema
from services.graph_ingestion_service import ingest_graph


async def run(reset: bool, embed: bool) -> None:
    graph = load_graph(settings.extracted_graph_path)
    schema = load_schema(settings.graph_schema_path)
    if not settings.neo4j_flag:
        await init_db()
    try:
        summary = await ingest_graph(graph, schema, reset=reset, embed=embed)
    finally:
        await close_driver()
        if not settings.neo4j_flag:
            await close_db()
    target = (
        f"Neo4j database '{settings.neo4j_database}'"
        if settings.neo4j_flag
        else f"SQLite database '{settings.sqlite_path.name}'"
    )
    print(f"Ingested into {target}:")
    print(json.dumps(summary, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="Delete all nodes in the database first")
    parser.add_argument("--no-embed", action="store_true", help="Skip embeddings even if EMBED_MODEL_PATH is set")
    args = parser.parse_args()
    asyncio.run(run(reset=args.reset, embed=not args.no_embed))


if __name__ == "__main__":
    main()
