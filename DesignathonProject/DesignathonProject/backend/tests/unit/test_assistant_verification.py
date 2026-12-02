"""Citation verification and the contact shown under assistant answers."""

from schemas.assistant import AnswerCitation, AssistantAnswer
from services.assistant.answerer import contact_line, verify
from services.assistant.policy_search import PolicyContext
from services.company_graph.nodes import EvidenceNode


def node(label, node_id, title, snapshot, relationships=()):
    return EvidenceNode(label=label, id=node_id, title=title, snapshot=snapshot, method="test", relationships=list(relationships))


CISO = node("Owner", "OWN-CISO", "Rahul Mehta", {"name": "Rahul Mehta", "role": "Chief Information Security Officer"})
DPO = node("Owner", "OWN-DPO", "Meera Kulkarni", {"name": "Meera Kulkarni", "role": "Data Protection Officer"})
POLICY = node("Policy", "SEC-ISP", "Information Security Policy", {"title": "Information Security Policy"},
              [{"type": "OWNED_BY", "from": "SEC-ISP", "to": "OWN-CISO"}])
SECTION = node(
    "PolicySection", "SEC-ISP-2", "Information Security Policy > 2 Access Control",
    {"text": "Passwords must never be shared with anyone, including colleagues and IT staff."},
    [{"type": "HAS_SECTION", "from": "SEC-ISP", "to": "SEC-ISP-2"}],
)
CONTEXT = PolicyContext(nodes=[POLICY, SECTION, CISO, DPO])
QUOTE = "Passwords must never be shared with anyone"


def answer(quote=QUOTE, node_id="SEC-ISP-2", verdict="not_allowed", follow_up=None):
    return AssistantAnswer(
        answer="No.", verdict=verdict, citations=[AnswerCitation(node_id=node_id, quote=quote)], follow_up=follow_up,
    )


def test_verified_citation_keeps_the_verdict():
    result = verify(answer(), CONTEXT)
    assert result.grounded and result.verdict == "not_allowed"
    assert result.citations[0]["node_id"] == "SEC-ISP-2"


def test_citation_outside_the_context_is_dropped_and_verdict_withdrawn():
    result = verify(answer(node_id="SEC-OTHER-9"), CONTEXT)
    assert not result.grounded and result.verdict == "unclear"
    assert result.follow_up is None


def test_made_up_quote_is_dropped():
    result = verify(answer(quote="Sharing passwords is fine when a manager approves"), CONTEXT)
    assert not result.grounded


def test_contact_is_the_owner_of_the_cited_policy():
    assert verify(answer(), CONTEXT).follow_up == "Rahul Mehta (Chief Information Security Officer), owner of the Information Security Policy"


def test_contact_naming_an_unrelated_owner_is_replaced():
    result = verify(answer(follow_up="Meera Kulkarni (Data Protection Officer)"), CONTEXT)
    assert result.follow_up.startswith("Rahul Mehta")
    assert any("Replaced the contact" in note for note in result.validation_notes)


def test_contact_naming_the_right_owner_is_kept():
    proposed = "Rahul Mehta (CISO), owner of the Information Security Policy"
    assert verify(answer(follow_up=proposed), CONTEXT).follow_up == proposed


def test_contact_line_without_role():
    owner = node("Owner", "OWN-X", "Sam", {"name": "Sam"})
    assert contact_line(owner, POLICY) == "Sam, owner of the Information Security Policy"
