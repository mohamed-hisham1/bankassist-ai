from pathlib import Path

import pytest

from app.rag.embedder import FakeEmbedder
from app.rag.embedding_text import build_embedding_text
from app.rag.ingest import ingest_policies
from app.rag.policy_loader import load_policies
from app.rag.retriever import PolicyRetriever
from app.schemas.retrieval import RetrievalStatus
from app.core.config import settings

POLICY_FOLDER = Path(__file__).resolve().parents[1] / "data" / "policies"


@pytest.fixture
def policies(session):
    """Load the real policies and store them with fake vectors."""
    loaded = load_policies(POLICY_FOLDER)
    ingest_policies(session, loaded, FakeEmbedder())
    return loaded


def test_close_chunk_is_found(session, policies):
    chunk = policies[0].chunks[1]
    result = PolicyRetriever(session, FakeEmbedder()).search(build_embedding_text(chunk))
    best = result.chunks[0]
    assert best.chunk_id == chunk.chunk_id


def test_guardrails_are_not_searched_but_always_attached(session, policies):
    result = PolicyRetriever(session, FakeEmbedder(), top_k=30).search("card declined")
    found = {c.chunk_id for c in result.chunks}
    guardrails = {c.chunk_id for c in result.guardrails}
    assert guardrails == {"CARD-001-S6", "CMP-001-S5", "FRD-001-S5", "TR-001-S5"}
    assert not found & guardrails


def test_results_are_sorted_nearest_first(session, policies):
    result = PolicyRetriever(session, FakeEmbedder(), top_k=10).search("card declined atm")
    distances = [c.distance for c in result.chunks]
    assert distances == sorted(distances)


@pytest.mark.parametrize("top_k", [1, 3, 5])
def test_top_k_limits_the_number_of_results(session, policies, top_k):
    result = PolicyRetriever(session, FakeEmbedder(), top_k=top_k).search("transfer pending")
    assert len(result.chunks) == top_k


def test_without_a_cutoff_far_chunks_are_still_returned(session, policies):
    result = PolicyRetriever(session, FakeEmbedder()).search("zzzz qqqq")
    assert result.status == RetrievalStatus.OK
    assert len(result.chunks) == 4


def test_cutoff_removes_far_chunks_and_gives_no_relevant_policy(session, policies):
    retriever = PolicyRetriever(session, FakeEmbedder(), max_distance=0.5)
    result = retriever.search("zzzz qqqq")
    assert result.status == RetrievalStatus.NO_RELEVANT_POLICY
    assert result.chunks == []


def test_cutoff_keeps_a_close_chunk(session, policies):
    chunk = policies[1].chunks[0]
    retriever = PolicyRetriever(session, FakeEmbedder(), max_distance=0.5)
    result = retriever.search(build_embedding_text(chunk))
    assert result.status == RetrievalStatus.OK
    assert result.chunks[0].chunk_id == chunk.chunk_id


def test_empty_table_gives_no_relevant_policy(session):
    result = PolicyRetriever(session, FakeEmbedder()).search("card declined")
    assert result.status == RetrievalStatus.NO_RELEVANT_POLICY
    assert result.chunks == []


def test_blank_query_is_rejected(session):
    with pytest.raises(ValueError):
        PolicyRetriever(session, FakeEmbedder()).search("   ")


def test_wrong_vector_size_is_rejected(session):
    with pytest.raises(ValueError):
        PolicyRetriever(session, FakeEmbedder(dimensions=10)).search("card declined")


def test_top_k_below_one_is_rejected(session):
    with pytest.raises(ValueError):
        PolicyRetriever(session, FakeEmbedder(), top_k=0)


def test_configured_cutoff_is_the_value_chosen_from_the_eval():
    # If you change these, run scripts/eval_retrieval.py again and update this test on purpose.
    assert settings.retrieval_top_k == 4
    assert settings.retrieval_max_distance == 0.33


def test_from_settings_applies_the_configured_cutoff(session, policies):
    retriever = PolicyRetriever.from_settings(session, FakeEmbedder())

    far = retriever.search("zzzz qqqq")
    assert far.status == RetrievalStatus.NO_RELEVANT_POLICY
    assert far.chunks == []

    chunk = policies[0].chunks[1]
    close = retriever.search(build_embedding_text(chunk))
    assert close.status == RetrievalStatus.OK
    assert close.chunks[0].chunk_id == chunk.chunk_id


def test_guardrails_are_not_searched_but_always_attached(session, policies):
    result = PolicyRetriever(session, FakeEmbedder(), top_k=30).search("card declined")
    found = {c.chunk_id for c in result.chunks}
    guardrails = {c.chunk_id for c in result.guardrails}
    assert guardrails == {"CARD-001-S6", "CMP-001-S5", "FRD-001-S5", "TR-001-S5"}
    assert not found & guardrails