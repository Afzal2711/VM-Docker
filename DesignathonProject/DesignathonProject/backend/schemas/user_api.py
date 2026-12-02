"""Request and response models for sign-in and user management."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from database.models import UserRole


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: UserRole
    employee_id: str | None = None
    job_title: str | None = None
    department: str | None = None
    is_active: bool
    last_login_at: datetime | None = None

    @computed_field
    @property
    def status(self) -> str:
        return "Active" if self.is_active else "Suspended"


class LoginOut(BaseModel):
    token: str
    user: UserOut


class UserInviteIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    role: UserRole
    name: str | None = Field(None, max_length=128, description="Defaults to a name made from the email address")


class UserUpdateIn(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None
