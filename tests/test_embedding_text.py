from pathlib import Path

from app.rag.embedding_text import DISCLAIMER, build_embedding_text
from app.rag.policy_loader import load_policies
from app.schemas.policy import PolicyChunk


def make_chunk(text: str) -> PolicyChunk:
    return PolicyChunk(
        chunk_id="TST-001-S1",
        policy_id="TST-001",
        policy_title="Test Policy",
        policy_version="1.0",
        section_title="Duplicate charges",
        text=text,
    )


def test_titles_come_before_the_text():
    result = build_embedding_text(make_chunk("Wait 3 business days."))
    assert result == "Test Policy - Duplicate charges\\\\nWait 3 business days."


def test_disclaimer_is_removed():
    result = build_embedding_text(make_chunk(f"This policy covers cards. {DISCLAIMER}"))
    assert "synthetic" not in result
    assert result.endswith("This policy covers cards.")


def test_no_real_policy_chunk_keeps_the_disclaimer():
    folder = Path(__file__).resolve().parents[1] / "data" / "policies"
    for policy in load_policies(folder):
        for chunk in policy.chunks:
            assert "synthetic" not in build_embedding_text(chunk)

