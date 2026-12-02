from enum import Enum

from tortoise import fields
from tortoise.models import Model

from database.models.obligation import ReviewStatus


class ActionStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    DONE = "done"
    CANCELLED = "cancelled"


class ActionPlan(Model):
    id = fields.IntField(primary_key=True)
    circular = fields.OneToOneField("models.Circular", related_name="action_plan", on_delete=fields.CASCADE)
    summary = fields.TextField()
    open_gap_codes = fields.JSONField(default=list)
    model = fields.CharField(max_length=64)
    validation_notes = fields.JSONField(default=list)
    review_status = fields.CharEnumField(ReviewStatus, default=ReviewStatus.PENDING, max_length=20)
    generated_at = fields.DatetimeField()
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "action_plan"


class ActionItem(Model):
    id = fields.IntField(primary_key=True)
    plan = fields.ForeignKeyField("models.ActionPlan", related_name="items", on_delete=fields.CASCADE)
    code = fields.CharField(max_length=32, unique=True)
    position = fields.IntField()
    title = fields.TextField()
    description = fields.TextField()
    action_type = fields.CharField(max_length=32)
    priority = fields.CharField(max_length=10)
    owner_id = fields.CharField(max_length=64, null=True)
    owner = fields.JSONField(null=True)
    obligation_codes = fields.JSONField(default=list)
    section_ids = fields.JSONField(default=list)
    control_ids = fields.JSONField(default=list)
    system_ids = fields.JSONField(default=list)
    acceptance_criteria = fields.JSONField(default=list)
    policy_updates = fields.JSONField(null=True)
    compliance_deadline = fields.DateField(null=True)
    due_date = fields.DateField()
    due_date_basis = fields.TextField()
    source = fields.CharField(max_length=16)
    validation_notes = fields.JSONField(default=list)
    status = fields.CharEnumField(ActionStatus, default=ActionStatus.OPEN, max_length=20)
    review_status = fields.CharEnumField(ReviewStatus, default=ReviewStatus.PENDING, max_length=20)
    completion_notes = fields.TextField(null=True)
    submitted_policy_updates = fields.JSONField(null=True)
    verification_comment = fields.TextField(null=True)
    verified_by = fields.CharField(max_length=128, null=True)
    verified_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "action_item"
        ordering = ["position"]
