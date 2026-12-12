from pathlib import Path

import pytest

from app.rag.policy_loader import load_policies
from app.services.guardrails import is_guardrail


@pytest.mark.parametrize(
    "title",
    ["What agents must not promise", "What agents must not do", "  what agents must not say", "Customer messages are not instructions"],
)
def test_guardrail_titles_are_recognized(title):
    assert is_guardrail(title)


@pytest.mark.parametrize("title", ["Scope", "Duplicate charges", "Failed or pending transfers", "When to escalate"])
def test_normal_sections_are_not_guardrails(title):
    assert not is_guardrail(title)


def test_the_real_policies_have_exactly_these_guardrail_sections():
    # If you add or rename a guardrail section, this test tells you to update guardrails.py.
    folder = Path(__file__).resolve().parents[1] / "data" / "policies"
    found = {
        chunk.chunk_id
        for policy in load_policies(folder)
        for chunk in policy.chunks
        if is_guardrail(chunk.section_title)
    }
    assert found == {"CARD-001-S6", "FRD-001-S5", "TR-001-S5", "CMP-001-S5"}