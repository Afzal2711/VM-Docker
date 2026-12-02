import asyncio
from types import SimpleNamespace

import pytest

from services.company_graph import policy_updates


class FakeGraph:
    def __init__(self, current_text):
        self.current_text = current_text
        self.updates = []

    async def load_seeds(self, seeds):
        section_id = seeds[0][1]
        return {
            ("PolicySection", section_id): SimpleNamespace(
                snapshot={"breadcrumb": "Policy > Logging", "text": self.current_text},
            )
        }

    async def update_policy_sections(self, updates):
        self.updates.extend(updates)


class FakeGraphContext:
    def __init__(self, graph):
        self.graph = graph

    async def __aenter__(self):
        return self.graph

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FakeEmbeddingModel:
    async def aembed(self, texts):
        return [[0.1, 0.2] for _ in texts]


def test_approved_policy_update_writes_text_and_recomputed_embedding(monkeypatch):
    graph = FakeGraph("Retain logs for 30 days.")
    monkeypatch.setattr(policy_updates, "open_graph", lambda: FakeGraphContext(graph))
    monkeypatch.setattr(policy_updates, "get_embedding_model", lambda: FakeEmbeddingModel())

    result = asyncio.run(policy_updates.apply_policy_updates([{
        "section_id": "SEC-LOG-2",
        "current_text": "Retain logs for 30 days.",
        "proposed_text": "Retain logs for 90 days.",
    }]))

    assert result[0]["current_text"] == "Retain logs for 30 days."
    assert graph.updates[0]["proposed_text"] == "Retain logs for 90 days."
    assert graph.updates[0]["embedding"] == [0.1, 0.2]


def test_policy_update_rejects_text_changed_since_action_was_drafted(monkeypatch):
    graph = FakeGraph("Retain logs for 60 days.")
    monkeypatch.setattr(policy_updates, "open_graph", lambda: FakeGraphContext(graph))

    with pytest.raises(policy_updates.PolicySectionUpdateError, match="changed after this action"):
        asyncio.run(policy_updates.apply_policy_updates([{
            "section_id": "SEC-LOG-2",
            "current_text": "Retain logs for 30 days.",
            "proposed_text": "Retain logs for 90 days.",
        }]))

    assert graph.updates == []
