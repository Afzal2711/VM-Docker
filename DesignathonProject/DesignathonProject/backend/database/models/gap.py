from enum import Enum

from tortoise import fields
from tortoise.models import Model

from database.models.obligation import ReviewStatus


class Coverage(str, Enum):
    COVERED = "covered"
    PARTIALLY_COVERED = "partially_covered"
    NOT_COVERED = "not_covered"


class ObligationMatch(Model):
    """A company graph node retrieved as evidence for an obligation, frozen as it was at retrieval time."""

    id = fields.IntField(primary_key=True)
    obligation = fields.ForeignKeyField("models.Obligation", related_name="matches", on_delete=fields.CASCADE)
    node_label = fields.CharField(max_length=32)
    node_id = fields.CharField(max_length=64)
    title = fields.TextField(null=True)
    score = fields.FloatField(null=True)
    method = fields.CharField(max_length=16)
    rank = fields.IntField()
    via = fields.TextField(null=True)
    snapshot = fields.JSONField()
    relationships = fields.JSONField(default=list)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "obligation_match"
        ordering = ["obligation_id", "rank"]


class GapAssessment(Model):
    id = fields.IntField(primary_key=True)
    obligation = fields.OneToOneField("models.Obligation", related_name="gap_assessment", on_delete=fields.CASCADE)
    coverage = fields.CharEnumField(Coverage, max_length=20)
    severity = fields.CharField(max_length=10, null=True)
    rationale = fields.TextField()
    plain_summary = fields.TextField(null=True)
    evidence = fields.JSONField(default=list)
    missing_requirements = fields.JSONField(default=list)
    section_ids = fields.JSONField(default=list)
    control_ids = fields.JSONField(default=list)
    system_ids = fields.JSONField(default=list)
    owner_ids = fields.JSONField(default=list)
    recommended_actions = fields.JSONField(default=list)
    confidence = fields.CharField(max_length=10)
    confidence_score = fields.FloatField(null=True)
    validation_notes = fields.JSONField(default=list)

    context_snapshot = fields.TextField()
    context_hash = fields.CharField(max_length=64)
    model = fields.CharField(max_length=64)
    review_status = fields.CharEnumField(ReviewStatus, default=ReviewStatus.PENDING, max_length=20)
    reviewer_comment = fields.TextField(null=True)
    reviewed_by = fields.CharField(max_length=128, null=True)
    reviewed_at = fields.DatetimeField(null=True)
    draft_text = fields.TextField(null=True)
    action_text = fields.TextField(null=True)
    assessed_at = fields.DatetimeField()
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "gap_assessment"
