from tortoise import fields
from tortoise.models import Model


class AuditEvent(Model):
    """One entry in the compliance audit trail. circular_id is a plain column, not a foreign key, so the trail
    outlives a deleted circular."""

    id = fields.IntField(primary_key=True)
    actor = fields.CharField(max_length=128)
    action = fields.CharField(max_length=128)
    target = fields.TextField()
    detail = fields.TextField(null=True)
    circular_id = fields.IntField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "audit_event"
        ordering = ["-id"]
