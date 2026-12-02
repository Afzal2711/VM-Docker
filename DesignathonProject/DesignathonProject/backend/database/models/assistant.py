from tortoise import fields
from tortoise.models import Model


class AssistantExchange(Model):
    """A question put to the policy assistant and the answer given, with the company context it was based on."""

    id = fields.IntField(primary_key=True)
    question = fields.TextField()
    answer = fields.TextField()
    verdict = fields.CharField(max_length=20)
    grounded = fields.BooleanField()
    citations = fields.JSONField(default=list)
    sources = fields.JSONField(default=list)
    follow_up = fields.TextField(null=True)
    validation_notes = fields.JSONField(default=list)
    context_snapshot = fields.TextField()
    context_hash = fields.CharField(max_length=64)
    model = fields.CharField(max_length=64)
    asked_by = fields.CharField(max_length=128, null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "assistant_exchange"
        ordering = ["-id"]
