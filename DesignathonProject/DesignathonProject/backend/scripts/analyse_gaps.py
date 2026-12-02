"""Runs gap analysis on circulars whose obligations are already extracted, without starting the API server.

Run from the backend folder:
    python -m scripts.analyse_gaps 2          # one circular
    python -m scripts.analyse_gaps 1 2        # several circulars
"""

import argparse
import asyncio

from database import close_db, init_db
from database.neo4j_client import close_driver
from repositories import circular_repository, gap_repository
from services.circulars.exporter import export_path
from services.circulars.pipeline import CircularPipeline
from utils.embedding_model import get_embedding_model
from utils.llm import get_llm


def _print_event(circular_id: int, event: dict) -> None:
    progress = f"{event['progress'] * 100:5.1f}%" if event["progress"] is not None else "      "
    print(f"  [{circular_id}] {progress} {event['stage']:<13} {event['message']}")


async def run(circular_ids: list[int]) -> None:
    await init_db()
    llm = get_llm()
    pipeline = CircularPipeline(llm, get_embedding_model(), publish=_print_event)
    try:
        for circular_id in circular_ids:
            circular = await circular_repository.get(circular_id)
            if circular is None:
                print(f"Circular {circular_id} not found")
                continue
            print(f"{circular.file_name} (circular {circular_id})")
            await pipeline.run_gap_analysis(circular_id)
            await circular.refresh_from_db()
            print(f"  -> status={circular.status.value} {await gap_repository.summary(circular_id)}")
            print(f"  -> export: {await export_path(circular)}")
            if circular.error:
                print(f"  -> error: {circular.error}")
    finally:
        await llm.aclose()
        await close_driver()
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("circular_ids", nargs="+", type=int, help="Ids of circulars to analyse")
    asyncio.run(run(parser.parse_args().circular_ids))


if __name__ == "__main__":
    main()
