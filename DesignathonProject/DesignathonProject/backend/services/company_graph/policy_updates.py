"""Applies compliance-approved policy text to the active company graph."""

from services.company_graph.access import open_graph
from services.embedding_service import node_embedding_text
from utils.embedding_model import get_embedding_model


class PolicySectionUpdateError(RuntimeError):
    pass


async def apply_policy_updates(updates: list[dict]) -> list[dict]:
    if not updates:
        return []
    section_ids = [update["section_id"] for update in updates]
    if len(section_ids) != len(set(section_ids)):
        raise PolicySectionUpdateError("An action cannot update the same policy section more than once")

    async with open_graph() as graph:
        sections = await graph.load_seeds([
            ("PolicySection", section_id, 0.0, "action verification")
            for section_id in section_ids
        ])
        pending: list[dict] = []
        resolved: list[dict] = []
        for update in updates:
            section = sections.get(("PolicySection", update["section_id"]))
            if section is None:
                raise PolicySectionUpdateError(f"Policy section {update['section_id']} no longer exists")
            current_text = section.snapshot.get("text") or ""
            expected_text = update.get("current_text") or ""
            proposed_text = update["proposed_text"].strip()
            if not proposed_text:
                raise PolicySectionUpdateError(f"Policy section {update['section_id']} needs proposed text")
            if current_text not in (expected_text, proposed_text):
                raise PolicySectionUpdateError(
                    f"Policy section {update['section_id']} changed after this action was created; "
                    "review its current text before approving"
                )
            resolved.append({**update, "current_text": current_text, "proposed_text": proposed_text})
            if current_text == proposed_text:
                continue
            properties = {**section.snapshot, "text": proposed_text}
            pending.append({
                "section_id": update["section_id"],
                "proposed_text": proposed_text,
                "embedding_text": node_embedding_text("PolicySection", properties),
            })

        if pending:
            vectors = await get_embedding_model().aembed([update["embedding_text"] for update in pending])
            for update, vector in zip(pending, vectors):
                update["embedding"] = vector
            await graph.update_policy_sections(pending)
    return resolved
