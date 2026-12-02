"""Routing of live review and regulation questions away from policy retrieval."""

import asyncio
from types import SimpleNamespace

import pytest

from database.models import Circular, Obligation, UserRole
from services.assistant import workspace_data
from services.assistant.workspace_data import _matching_circulars, classify_workspace_question


@pytest.mark.parametrize("question", [
    "How many obligations are left for a review?",
    "How many obligations are still pending in the review queue?",
])
def test_classifies_pending_obligation_questions(question):
    assert classify_workspace_question(question) == "pending_obligations"


@pytest.mark.parametrize("question", [
    "Which obligation do I need to complete first?",
    "What is my highest priority action?",
])
def test_classifies_obligation_prioritization_questions(question):
    assert classify_workspace_question(question) == "obligation_priority"


@pytest.mark.parametrize("question", [
    "How many regulations do we have?",
    "What is the total number of circulars in the workspace?",
])
def test_classifies_regulation_count_questions(question):
    assert classify_workspace_question(question) == "regulation_count"


@pytest.mark.parametrize("question,intent", [
    ("what all obligations assigned to priya nair", "obligation_assignments"),
    ("what regulation i have", "regulation_count"),
])
def test_classifies_casual_workspace_questions(question, intent):
    assert classify_workspace_question(question) == intent


@pytest.mark.parametrize("question", [
    "Who is assigned to the SEBI circular?",
    "Which owner is responsible for this regulation?",
])
def test_classifies_regulation_assignment_questions(question):
    assert classify_workspace_question(question) == "regulation_assignments"


def test_leaves_policy_questions_for_policy_retrieval():
    assert classify_workspace_question("Can we store customer KYC documents in Google Drive?") is None


def test_matches_a_regulation_by_its_circular_number():
    circular = SimpleNamespace(
        circular_no="SEBI/HO/38/14/2026",
        file_name="sebi-circular.pdf",
        issuer="Securities and Exchange Board of India",
        subject="Client onboarding controls",
    )
    assert _matching_circulars("Who is assigned to SEBI/HO/38/14/2026?", [circular]) == [circular]


def test_matches_rbi_by_common_regulator_alias():
    circular = SimpleNamespace(
        circular_no="RBI/2026/42",
        file_name="rbi-circular.pdf",
        issuer="Reserve Bank of India",
        subject="Digital payment security",
    )
    assert _matching_circulars("Who owns the RBI circular?", [circular]) == [circular]


def test_named_owner_question_returns_their_obligation_records(monkeypatch):
    action = SimpleNamespace(
        owner={"name": "Priya Nair"},
        obligation_codes=["OBL-01"],
        status=SimpleNamespace(value="in_progress"),
        code="ACT-01",
        title="Update access review procedure",
    )
    obligation = SimpleNamespace(code="OBL-01", text="Review privileged access every quarter.")
    circular = SimpleNamespace(
        id=1,
        issuer="Securities and Exchange Board of India",
        circular_no="SEBI/2026/42",
        file_name="sebi-circular.pdf",
    )

    async def get_actions(email, role):
        return {1: [action]}

    async def get_obligations(**filters):
        return [obligation]

    async def get_circulars(**filters):
        return [circular]

    monkeypatch.setattr(workspace_data, "_actions_by_circular", get_actions)
    monkeypatch.setattr(Obligation, "filter", get_obligations)
    monkeypatch.setattr(Circular, "filter", get_circulars)

    context = asyncio.run(
        workspace_data._obligation_assignments(
            "what all obligations assigned to priya nair",
            None,
            UserRole.COMPLIANCE_OFFICER,
        )
    )

    assert "1 obligation is assigned to Priya Nair" in context.rendered
    assert "Review privileged access every quarter" in context.rendered
    assert "SEBI/2026/42" in context.rendered


def test_regulation_list_context_includes_each_title(monkeypatch):
    regulations = [
        SimpleNamespace(
            id=1,
            issuer="SEBI",
            circular_no="SEBI/2026/42",
            file_name="sebi-circular.pdf",
            status=SimpleNamespace(value="analysed"),
        )
    ]

    class CircularQuery:
        async def order_by(self, *args):
            return regulations

    monkeypatch.setattr(Circular, "all", lambda: CircularQuery())

    context = asyncio.run(
        workspace_data._regulation_count(None, UserRole.COMPLIANCE_OFFICER)
    )

    assert "SEBI - SEBI/2026/42 is in the workspace" in context.rendered
