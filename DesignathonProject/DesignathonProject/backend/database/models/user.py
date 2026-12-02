from enum import Enum

from tortoise import fields
from tortoise.models import Model


class UserRole(str, Enum):
    """What a person may do in the workspace.

    Compliance officers run the regulatory workflow; action owners progress work assigned to their responsible-owner
    identity; administrators manage users and knowledge sources.
    """

    COMPLIANCE_OFFICER = "Compliance Officer"
    ADMINISTRATOR = "Administrator"
    ACTION_OWNER = "Action Owner"


class UserAccount(Model):
    """A person who can sign in with their work email."""

    id = fields.IntField(primary_key=True)
    email = fields.CharField(max_length=255, unique=True)
    name = fields.CharField(max_length=128)
    role = fields.CharEnumField(UserRole, max_length=32)
    employee_id = fields.CharField(max_length=32, null=True)
    job_title = fields.CharField(max_length=128, null=True)
    department = fields.CharField(max_length=128, null=True)
    password_hash = fields.CharField(max_length=255)
    is_active = fields.BooleanField(default=True)
    last_login_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "user_account"
        ordering = ["name"]


class ResponsibleOwner(Model):
    """A person accountable for policies, controls and systems, to whom the action planner assigns work.

    The id is the id of the Owner node in the company graph, which is also the owner_id stored on action items.
    Accounts with the matching work email can sign in as action owners and progress assigned work.
    """

    id = fields.CharField(max_length=64, primary_key=True)
    employee_id = fields.CharField(max_length=32, null=True)
    name = fields.CharField(max_length=128)
    role = fields.CharField(max_length=128, null=True)
    department = fields.CharField(max_length=128, null=True)
    email = fields.CharField(max_length=255, null=True)
    is_active = fields.BooleanField(default=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "responsible_owner"
        ordering = ["name"]
