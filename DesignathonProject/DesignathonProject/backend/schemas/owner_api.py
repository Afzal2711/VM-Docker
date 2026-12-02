"""Response model for owners read from the company graph."""

from pydantic import BaseModel


class OwnedNodeOut(BaseModel):
    label: str
    id: str


class OwnerOut(BaseModel):
    id: str
    name: str
    role: str | None = None
    department: str | None = None
    email: str | None = None
    employee_id: str | None = None
    owns: list[OwnedNodeOut] = []
