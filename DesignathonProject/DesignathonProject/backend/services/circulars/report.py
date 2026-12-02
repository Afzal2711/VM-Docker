"""Builds the circular view with its obligation and open-gap counts."""

from database.models import Circular
from repositories import gap_repository
from schemas.circular_api import CircularOut

EMPTY_COUNTS = {"obligations": 0, "open_gaps": 0}


def _with_counts(circular: Circular, counts: dict[str, int]) -> CircularOut:
    out = CircularOut.model_validate(circular)
    out.obligation_count, out.open_gap_count = counts["obligations"], counts["open_gaps"]
    return out


async def circulars_out(circulars: list[Circular]) -> list[CircularOut]:
    counts = await gap_repository.counts_by_circular()
    return [_with_counts(circular, counts.get(circular.id, EMPTY_COUNTS)) for circular in circulars]


async def circular_out(circular: Circular) -> CircularOut:
    return (await circulars_out([circular]))[0]
