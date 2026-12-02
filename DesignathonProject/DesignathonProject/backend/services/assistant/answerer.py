"""Asks Gemini to answer a question from the retrieved company context and verifies its citations.

A citation is kept only when it names a node from the context and its quote matches one of that node's
properties (nearly verbatim for passages of three or more words, exactly for shorter values). An answer left
without any verified citation is marked ungrounded, and any verdict other than `unclear` is withdrawn. The
exception is `general`: a greeting or small-talk reply makes no policy claim, so it needs no citation.

The contact (`follow_up`) must be an owner of something the answer cites: the owner of a cited control or system,
or of the policy a cited section belongs to. A contact naming anyone else is replaced by the first such owner.
An ungrounded policy answer is sent to the compliance officer, since no policy owner can be inferred.
"""

from dataclasses import dataclass, field

from prompts.assistant import SYSTEM_INSTRUCTION, build_assistant_prompt
from repositories import owner_repository
from schemas.assistant import AssistantAnswer
from services.assistant.policy_search import PolicyContext
from services.company_graph.nodes import EvidenceNode
from services.text_match import normalise, quote_in
from utils.llm import GeminiLLM

MIN_QUOTE_WORDS = 3
PARENT_RELATIONSHIPS = ("HAS_SECTION", "HAS_SUBSECTION")
COMPLIANCE_ROLE = "compliance officer"


@dataclass
class VerifiedAnswer:
    answer: str
    verdict: str
    grounded: bool
    citations: list[dict]
    follow_up: str | None
    validation_notes: list[str] = field(default_factory=list)


def _quote_matches(quote: str, snapshot: dict) -> bool:
    values = [str(value) for value in snapshot.values() if isinstance(value, (str, int, float))]
    if len(quote.split()) >= MIN_QUOTE_WORDS:
        return any(quote_in(quote, value) for value in values)
    return any(normalise(quote) == normalise(value) for value in values)


def cited_owners(citations: list[dict], context: PolicyContext) -> list[tuple[EvidenceNode, EvidenceNode]]:
    """(owner, what they own) for each cited node, walking up from a section to its policy when needed."""
    edges = sorted({(e["type"], e["from"], e["to"]) for node in context.nodes for e in node.relationships})
    owned_by: dict[str, list[str]] = {}
    parent: dict[str, str] = {}
    for rel, start, end in edges:
        if rel == "OWNED_BY":
            owned_by.setdefault(start, []).append(end)
        elif rel in PARENT_RELATIONSHIPS:
            parent.setdefault(end, start)

    contacts: list[tuple[EvidenceNode, EvidenceNode]] = []
    for citation in citations:
        node_id, seen = citation["node_id"], set()
        while node_id and node_id not in seen and node_id not in owned_by:
            seen.add(node_id)
            node_id = parent.get(node_id)
        owned = context.get(node_id) if node_id else None
        for owner_id in owned_by.get(node_id, []) if owned else []:
            owner = context.get(owner_id)
            if owner is not None and owner.label == "Owner" and all(known.id != owner.id for known, _ in contacts):
                contacts.append((owner, owned))
    return contacts


def contact_line(owner: EvidenceNode, owned: EvidenceNode) -> str:
    name, role = owner.snapshot.get("name") or owner.id, owner.snapshot.get("role")
    return f"{name} ({role}), owner of the {owned.title}" if role else f"{name}, owner of the {owned.title}"


def _contact(proposed: str | None, citations: list[dict], context: PolicyContext, notes: list[str]) -> str | None:
    contacts = cited_owners(citations, context)
    if not contacts:
        if proposed:
            notes.append("Dropped the contact: nothing the answer cites has a linked owner")
        return None
    text = normalise(proposed or "")
    if text and any(normalise(owner.snapshot.get("name") or "") in text for owner, _ in contacts):
        return proposed
    if proposed:
        notes.append(f"Replaced the contact '{proposed}': it does not name an owner of the cited policy text")
    return contact_line(*contacts[0])


async def compliance_contact() -> str:
    officer = next((o for o in await owner_repository.list_owners() if COMPLIANCE_ROLE in (o.get("role") or "").lower()), None)
    return f"{officer['name']} ({officer['role']}), Compliance team" if officer else "The Compliance team"


def verify(answer: AssistantAnswer, context: PolicyContext) -> VerifiedAnswer:
    notes: list[str] = []
    citations: list[dict] = []
    for citation in answer.citations:
        node = context.get(citation.node_id.strip())
        if node is None:
            notes.append(f"Dropped a citation of {citation.node_id}: not in the retrieved context")
        elif not _quote_matches(citation.quote, node.snapshot):
            notes.append(f"Dropped a citation of {node.id}: the quote does not match the node")
        elif not any(existing["node_id"] == node.id and existing["quote"] == citation.quote for existing in citations):
            citations.append({"node_id": node.id, "node_label": node.label, "title": node.title, "quote": citation.quote})

    grounded = bool(citations)
    verdict = answer.verdict
    if not grounded and verdict not in ("unclear", "general"):
        notes.append(f"Verdict {verdict} withdrawn: no citation could be verified against the approved policies")
        verdict = "unclear"
    follow_up = _contact(answer.follow_up, citations, context, notes) if grounded else None
    return VerifiedAnswer(answer.answer, verdict, grounded, citations, follow_up, notes)


class PolicyAnswerer:
    def __init__(self, llm: GeminiLLM):
        self.llm = llm

    async def answer(self, question: str, context: PolicyContext, rendered: str) -> VerifiedAnswer:
        answer = await self.llm.generate_json(build_assistant_prompt(question, rendered), AssistantAnswer, SYSTEM_INSTRUCTION)
        verified = verify(answer, context)
        if not verified.grounded and verified.verdict != "general":
            verified.follow_up = await compliance_contact()
        return verified
