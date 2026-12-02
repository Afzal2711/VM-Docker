"""Drafts action plans from stored gap assessments, without starting the API server.

Run from the backend folder:
    python -m scripts.draft_action_plans 2        # one circular
    python -m scripts.draft_action_plans 1 2 3    # several circulars
"""

import argparse
import asyncio

from database import close_db, init_db
from database.neo4j_client import close_driver
from repositories import circular_repository
from services.action_plans.report import action_plan_out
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
            await pipeline.run_action_plan(circular_id)
            plan = await action_plan_out(circular_id)
            for item in plan.items if plan else []:
                print(f"  {item.code} [{item.priority}] due {item.due_date} owner={item.owner_id} "
                      f"closes {', '.join(item.obligation_codes)}: {item.title}")
    finally:
        await llm.aclose()
        await close_driver()
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("circular_ids", nargs="+", type=int, help="Ids of circulars to plan")
    asyncio.run(run(parser.parse_args().circular_ids))


if __name__ == "__main__":
    main()
