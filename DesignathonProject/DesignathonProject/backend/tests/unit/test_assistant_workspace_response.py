"""Workspace facts are answered by the LLM and source notes come from live records."""

import asyncio
from datetime import datetime, timezone

from database.models import UserRole
from schemas.assistant import WorkspaceAssistantAnswer
from services.assistant import assistant_service
from services.assistant.policy_search import PolicyContext
from services.assistant.workspace_data import WorkspaceContext
from services.company_graph.nodes import EvidenceNode


FACT = "1 applicable obligation is awaiting review."
NODE = EvidenceNode(
    label="Workspace",
    id="workspace:pending-obligations",
    title="Live review queue",
    snapshot={"fact": FACT},
    method="test",
)


class FakeLLM:
    model = "test-model"

    def __init__(self):
        self.prompt = ""
        self.instruction = ""
        self.calls = 0

    async def generate_json(self, prompt, schema, instruction):
        self.calls += 1
        self.prompt = prompt
        self.instruction = instruction
        return schema(answer="There is one obligation awaiting review.")


def test_workspace_answer_is_generated_by_llm_with_live_record_citations(monkeypatch):
    llm = FakeLLM()
    context = WorkspaceContext(
        context=PolicyContext([NODE]),
        sources=[{"label": "Workspace", "id": NODE.id, "title": NODE.title, "score": None, "method": "test"}],
        rendered=f"[Workspace {NODE.id}] {NODE.title}\n  fact: {FACT}",
    )

    async def get_context(question, role, email):
        return context

    async def save_exchange(**values):
        return {"id": 1, **values, "created_at": datetime.now(timezone.utc)}

    monkeypatch.setattr(assistant_service, "answer_workspace_question", get_context)
    monkeypatch.setattr(assistant_service.assistant_repository, "add", save_exchange)

    result = asyncio.run(
        assistant_service.AssistantService(llm, object()).ask(
            "How many obligations are left for review?", role=UserRole.COMPLIANCE_OFFICER
        )
    )

    assert "LIVE WORKSPACE RECORDS" in llm.prompt
    assert "list the regulations" in llm.instruction
    assert "assigned to a named person" in llm.instruction
    assert llm.calls == 1
    assert result.answer == "There is one obligation awaiting review."
    assert result.grounded
    assert result.citations[0].node_id == NODE.id
