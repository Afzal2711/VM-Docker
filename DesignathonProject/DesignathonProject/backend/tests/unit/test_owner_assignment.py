"""Fallback owner choice and the owner directory shown to the LLM."""

from services.action_plans.owner_assigner import default_owner, render_directory

OWNERS = {
    "OWN-CISO": {"name": "Rahul Mehta", "role": "Chief Information Security Officer", "department": "Security"},
    "OWN-CCO": {"name": "Ananya Rao", "role": "Chief Compliance Officer", "department": "Compliance"},
    "OWN-IT": {"name": "Suresh Iyer", "role": "Head of IT Infrastructure", "department": "IT", "owns": ["Logging"]},
}


def test_linked_owner_wins():
    assert default_owner(["OWN-IT"], OWNERS) == "OWN-IT"


def test_unknown_linked_owners_are_skipped():
    assert default_owner(["OWN-GONE", "OWN-CISO"], OWNERS) == "OWN-CISO"


def test_compliance_officer_is_the_fallback():
    assert default_owner([], OWNERS) == "OWN-CCO"


def test_first_owner_when_there_is_no_compliance_officer():
    owners = {key: value for key, value in OWNERS.items() if key != "OWN-CCO"}
    assert default_owner([], owners) == "OWN-CISO"


def test_no_owner_when_directory_is_empty():
    assert default_owner(["OWN-IT"], {}) is None


def test_directory_lists_every_owner_sorted_with_what_they_own():
    lines = render_directory(OWNERS).splitlines()
    assert [line.split(":")[0] for line in lines] == ["- OWN-CCO", "- OWN-CISO", "- OWN-IT"]
    assert lines[2].endswith("; owns Logging")
