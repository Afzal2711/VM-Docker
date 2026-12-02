"""Runs the circular ingestion pipeline on PDF files without starting the API server.

Run from the backend folder:
    python -m scripts.ingest_circulars                  # every circular PDF in backend/documents
    python -m scripts.ingest_circulars path/to/a.pdf    # specific files
    python -m scripts.ingest_circulars --force          # re-process files that were ingested before
"""

import argparse
import asyncio
from pathlib import Path

from config import settings
from database import close_db, init_db
from database.neo4j_client import close_driver
from repositories import circular_repository, obligation_repository
from services.circulars.circular_service import CircularService
from services.circulars.pipeline import CircularPipeline
from services.task_registry import TaskRegistry
from utils.embedding_model import get_embedding_model
from utils.llm import get_llm

COMPANY_DOCUMENTS = {settings.handbook_pdf_name}


def _default_files() -> list[Path]:
    return sorted(path for path in settings.documents_dir.glob("*.pdf") if path.name not in COMPANY_DOCUMENTS)


def _print_event(circular_id: int, event: dict) -> None:
    progress = f"{event['progress'] * 100:5.1f}%" if event["progress"] is not None else "      "
    print(f"  [{circular_id}] {progress} {event['stage']:<13} {event['message']}")


async def _summarise(circular_id: int) -> None:
    circular = await circular_repository.get(circular_id)
    obligations = await obligation_repository.list_for_circular(circular_id)
    clauses = await circular_repository.list_clauses(circular_id)
    print(f"  -> status={circular.status.value} sections={len(clauses)} obligations={len(obligations)} "
          f"applicable={sum(1 for o in obligations if o.applicable)} "
          f"unverified_citations={sum(1 for o in obligations if not o.quote_verified)}")
    if circular.error:
        print(f"  -> error: {circular.error}")


async def run(files: list[Path], force: bool) -> None:
    await init_db()
    llm = get_llm()
    pipeline = CircularPipeline(llm, get_embedding_model(), publish=_print_event)
    service = CircularService(pipeline, TaskRegistry())
    try:
        for path in files:
            print(f"{path.name}")
            registration = await service.register(path.read_bytes(), path.name, force)
            if registration.duplicate:
                print(f"  already ingested as circular {registration.circular.id} "
                      f"({registration.circular.status.value}); use --force to re-process")
                continue
            await pipeline.run(registration.circular.id)
            await _summarise(registration.circular.id)
    finally:
        await llm.aclose()
        await close_driver()
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path, help="PDF files to ingest (default: circulars in backend/documents)")
    parser.add_argument("--force", action="store_true", help="Re-process files that were ingested before")
    args = parser.parse_args()
    asyncio.run(run(args.files or _default_files(), args.force))


if __name__ == "__main__":
    main()
