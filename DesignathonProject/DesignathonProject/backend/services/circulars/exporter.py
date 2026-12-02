"""Writes each processed circular to backend/extracted/<uploaded pdf name>.json, built from the SQLite records."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from config import settings
from database.models import Circular
from repositories import circular_repository, gap_repository
from schemas.circular_api import CircularOut, ClauseOut
from services.action_plans.report import action_plan_out
from services.gap_analysis.report import obligation_gaps

_UNSAFE_FILENAME_CHARS = str.maketrans({char: "_" for char in '<>:"/\\|?*'})


def _stem(file_name: str) -> str:
    return Path(file_name).stem.translate(_UNSAFE_FILENAME_CHARS).strip() or "circular"


async def export_path(circular: Circular) -> Path:
    """Named after the uploaded PDF; a later upload of a different PDF with the same name gets its id appended."""
    stem = _stem(circular.file_name)
    earlier = [
        other for other in await Circular.filter(id__lt=circular.id).only("id", "file_name")
        if _stem(other.file_name) == stem
    ]
    name = f"{stem}__{circular.id}" if earlier else stem
    return settings.extracted_dir / f"{name}.json"


async def export_circular(circular_id: int) -> Path:
    circular = await circular_repository.get(circular_id)
    if circular is None:
        raise LookupError(f"Circular {circular_id} not found")
    document = {
        "circular": CircularOut.model_validate(circular).model_dump(mode="json"),
        "sections": [
            ClauseOut.model_validate(clause).model_dump(mode="json", exclude={"id"})
            for clause in await circular_repository.list_clauses(circular_id)
        ],
        "obligations": [gap.model_dump(mode="json", exclude={"id"}) for gap in await obligation_gaps(circular_id)],
        "summary": await gap_repository.summary(circular_id),
        "action_plan": plan.model_dump(mode="json") if (plan := await action_plan_out(circular_id)) else None,
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }

    path = await export_path(circular)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)
    return path
