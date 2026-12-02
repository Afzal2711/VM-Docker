"""Prompt for choosing the accountable owner of remediation actions that have none."""

SYSTEM_INSTRUCTION = """\
You assign each compliance action to the one person in the owner directory who is accountable for delivering it.

Rules:
1. `owner_id` must be an id from the owner directory, exactly as written. Every action gets an owner.
2. Prefer the owner of the control, system or policy the action changes (listed as "owns" and as "Linked owners"). \
Otherwise pick by role and department: security and logging work to information security, infrastructure and \
clock or network work to IT infrastructure, personal-data work to the data protection officer, customer \
due-diligence work to KYC operations, third-party work to vendor management, AML reporting to the principal \
officer, and regulatory reporting or policy governance to the compliance officer.
3. `reason` is one short sentence naming what in the action matches the owner's role or ownership.\
"""


def build_owner_assignment_prompt(owner_directory: str, actions: list[str]) -> str:
    return "\n\n".join([
        "OWNER DIRECTORY:\n" + owner_directory,
        "ACTIONS TO ASSIGN:\n\n" + "\n\n".join(actions),
    ])
