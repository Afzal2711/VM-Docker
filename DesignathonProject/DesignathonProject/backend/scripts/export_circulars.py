"""Regenerates backend/extracted/<uploaded pdf name>.json from the SQLite records.

Run from the backend folder:
    python -m scripts.export_circulars          # every circular
    python -m scripts.export_circulars 1 2      # specific circulars
"""

import argparse
import asyncio

from database import close_db, init_db
from repositories import circular_repository
from services.circulars.exporter import export_circular


async def run(circular_ids: list[int]) -> None:
    await init_db()
    try:
        ids = circular_ids or sorted(circular.id for circular in await circular_repository.list_all())
        for circular_id in ids:
            print(f"circular {circular_id} -> {await export_circular(circular_id)}")
    finally:
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("circular_ids", nargs="*", type=int, help="Ids of circulars to export (default: all)")
    asyncio.run(run(parser.parse_args().circular_ids))


if __name__ == "__main__":
    main()
