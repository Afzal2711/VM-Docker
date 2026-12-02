"""Pure helpers of user management."""

import pytest

from services.auth.user_service import _valid_email, name_from_email


@pytest.mark.parametrize(("email", "name"), [
    ("priya.nair@arthveda.in", "Priya Nair"),
    ("rahul_mehta@arthveda.in", "Rahul Mehta"),
    ("admin@aegis.ai", "Admin"),
])
def test_name_from_email(email, name):
    assert name_from_email(email) == name


@pytest.mark.parametrize("email", ["a@b.co", "first.last@company.example.in"])
def test_valid_emails(email):
    assert _valid_email(email)


@pytest.mark.parametrize("email", ["", "plain", "@nouser.com", "a@b", "a@b.", "a@@b.com", "a b@c.com", "a@.com"])
def test_invalid_emails(email):
    assert not _valid_email(email)
