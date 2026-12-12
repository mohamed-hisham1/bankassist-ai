"""Which policy sections are guardrails.

A guardrail section tells the agent what it must NOT do or promise. It limits the AI,
so it is never a source: it cannot be cited, and no number or deadline may be taken from it.
"""

# Matched against the start of the section title. A test checks this list against the real policies.
_GUARDRAIL_TITLE_STARTS = ("what agents must not", "customer messages are not instructions")


def is_guardrail(section_title: str) -> bool:
    return section_title.strip().lower().startswith(_GUARDRAIL_TITLE_STARTS)