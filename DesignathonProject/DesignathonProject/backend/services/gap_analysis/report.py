"""Builds the obligation-with-gap view shared by the API and the JSON export."""

from database.models import Coverage
from repositories import gap_repository
from repositories.gap_repository import ObligationGap
from schemas.circular_api import ObligationOut
from schemas.gap_api import GapAssessmentOut, MatchOut, ObligationGapOut


def to_obligation_gap_out(gap: ObligationGap) -> ObligationGapOut:
    return ObligationGapOut(
        **ObligationOut.model_validate(gap.obligation).model_dump(),
        gap_assessment=GapAssessmentOut.model_validate(gap.assessment) if gap.assessment else None,
        matches=[MatchOut.model_validate(match) for match in gap.matches],
    )


async def obligation_gaps(circular_id: int, coverage: Coverage | None = None) -> list[ObligationGapOut]:
    return [to_obligation_gap_out(gap) for gap in await gap_repository.list_for_circular(circular_id, coverage)]
