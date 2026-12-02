from enum import Enum

from tortoise import fields
from tortoise.models import Model


class ReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"


class Obligation(Model):
    id = fields.IntField(primary_key=True)
    code = fields.CharField(max_length=32, unique=True)
    circular = fields.ForeignKeyField("models.Circular", related_name="obligations", on_delete=fields.CASCADE)
    clause = fields.ForeignKeyField(
        "models.CircularClause", related_name="obligations", null=True, on_delete=fields.SET_NULL
    )
    clause_ref = fields.CharField(max_length=64)
    position = fields.IntField()

    citation = fields.TextField()
    text = fields.TextField()
    obligated_entity = fields.CharField(max_length=255)
    entity_aliases = fields.JSONField(default=list)
    obligation_type = fields.CharField(max_length=32)
    topic = fields.CharField(max_length=255)
    timeframes = fields.JSONField(default=list)
    conditions = fields.TextField(null=True)
    referenced_clauses = fields.JSONField(default=list)
    related_obligations = fields.JSONField(default=list)
    external_references = fields.JSONField(default=list)
    confidence = fields.CharField(max_length=10)
    quote_verified = fields.BooleanField(default=False)
    # Page of the PDF where the cited quote starts; null for obligations extracted before pages were tracked.
    citation_page = fields.IntField(null=True)

    applicable = fields.BooleanField(null=True)
    applicability_evidence = fields.JSONField(null=True)

    review_status = fields.CharEnumField(ReviewStatus, default=ReviewStatus.PENDING, max_length=20)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "obligation"
        ordering = ["position"]
