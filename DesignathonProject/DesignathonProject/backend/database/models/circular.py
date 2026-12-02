from enum import Enum

from tortoise import fields
from tortoise.models import Model


class CircularStatus(str, Enum):
    QUEUED = "queued"
    PARSING = "parsing"
    STRUCTURING = "structuring"
    EXTRACTING = "extracting"
    CONSOLIDATING = "consolidating"
    EXTRACTED = "extracted"
    ANALYSING = "analysing"
    ANALYSED = "analysed"
    PLANNING = "planning"
    PLANNED = "planned"
    FAILED = "failed"


IN_PROGRESS_STATUSES = (
    CircularStatus.QUEUED,
    CircularStatus.PARSING,
    CircularStatus.STRUCTURING,
    CircularStatus.EXTRACTING,
    CircularStatus.CONSOLIDATING,
    CircularStatus.ANALYSING,
    CircularStatus.PLANNING,
)


class Circular(Model):
    id = fields.IntField(primary_key=True)
    source_hash = fields.CharField(max_length=64, unique=True)
    file_name = fields.CharField(max_length=255)
    file_path = fields.CharField(max_length=500)
    page_count = fields.IntField(null=True)

    circular_no = fields.CharField(max_length=255, null=True)
    issuer = fields.CharField(max_length=255, null=True)
    subject = fields.TextField(null=True)
    issue_date = fields.DateField(null=True)
    effective_date = fields.DateField(null=True)
    metadata = fields.JSONField(null=True)
    plain_summary = fields.JSONField(null=True)

    status = fields.CharEnumField(CircularStatus, default=CircularStatus.QUEUED, max_length=20)
    error = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "circular"
        ordering = ["-created_at"]


class CircularClause(Model):
    id = fields.IntField(primary_key=True)
    circular = fields.ForeignKeyField("models.Circular", related_name="clauses", on_delete=fields.CASCADE)
    ref = fields.CharField(max_length=64)
    parent_ref = fields.CharField(max_length=64, null=True)
    title = fields.TextField(null=True)
    kind = fields.CharField(max_length=20)
    depth = fields.IntField()
    position = fields.IntField()
    text = fields.TextField()
    page_start = fields.IntField()
    page_end = fields.IntField()
    footnotes = fields.JSONField(default=list)
    chunk_index = fields.IntField(null=True)

    class Meta:
        table = "circular_clause"
        unique_together = (("circular", "ref"),)
        ordering = ["position"]


class ProcessingEvent(Model):
    id = fields.IntField(primary_key=True)
    circular = fields.ForeignKeyField("models.Circular", related_name="events", on_delete=fields.CASCADE)
    stage = fields.CharField(max_length=20)
    message = fields.TextField()
    progress = fields.FloatField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "processing_event"
        ordering = ["id"]
