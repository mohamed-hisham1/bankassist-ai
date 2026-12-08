import json
from pathlib import Path

import pytest

from app.rag.embedder import FakeEmbedder
from app.rag.embedding_text import build_embedding_text
from app.rag.eval_cases import EvalDataError, load_eval_cases, run_cases
from app.rag.ingest import ingest_policies
from app.rag.metrics import CaseResult, recall_at_k, reciprocal_rank, summarize, threshold_report
from app.rag.policy_loader import load_policies
from app.rag.retriever import PolicyRetriever

ROOT = Path(__file__).resolve().parents[1]
POLICY_FOLDER = ROOT / "data" / "policies"
EVAL_FILE = ROOT / "data" / "eval" / "retrieval_eval.json"
DEV_TICKETS = ROOT / "data" / "sample_tickets" / "dev_tickets.json"
KNOWN_IDS = {"CARD-001-S2", "TR-001-S2"}


# ---------- metrics (pure math, no database) ----------


def test_recall_counts_expected_chunks_found_in_top_k():
    assert recall_at_k(["a", "b", "c"], ["b"], k=3) == 1.0
    assert recall_at_k(["a", "b", "c"], ["b", "x"], k=3) == 0.5
    assert recall_at_k(["a", "b", "c"], ["c"], k=2) == 0.0


def test_recall_without_expected_chunks_is_an_error():
    with pytest.raises(ValueError):
        recall_at_k(["a"], [], k=1)


def test_reciprocal_rank_uses_the_first_expected_chunk():
    assert reciprocal_rank(["a", "b"], ["a"]) == 1.0
    assert reciprocal_rank(["a", "b"], ["b"]) == 0.5
    assert reciprocal_rank(["a", "b", "c"], ["c", "b"]) == 0.5
    assert reciprocal_rank(["a", "b"], ["z"]) == 0.0


def test_summarize_ignores_unanswerable_questions():
    results = [
        CaseResult("q1", "en", ["a"], [("a", 0.1), ("b", 0.2)]),
        CaseResult("q2", "en", ["b"], [("a", 0.1), ("b", 0.2)]),
        CaseResult("q3", "en", [], [("a", 0.9)]),
    ]
    summary = summarize(results, k_values=(1, 2))
    assert summary["answerable"] == 2
    assert summary["recall@1"] == 0.5
    assert summary["recall@2"] == 1.0
    assert summary["mrr"] == 0.75


def test_summarize_with_no_answerable_questions_gives_none():
    summary = summarize([CaseResult("q1", "ar", [], [("a", 0.9)])], k_values=(1,))
    assert summary["answerable"] == 0
    assert summary["mrr"] is None


def test_threshold_report_shows_the_trade_off():
    results = [
        CaseResult("good", "en", ["x"], [("y", 0.5), ("x", 0.3)]),
        CaseResult("nothing", "en", [], [("z", 0.6)]),
        CaseResult("empty", "en", [], []),
    ]
    rows = threshold_report(results, [0.2, 0.4, 0.7])
    assert [(r["answerable_kept"], r["unanswerable_rejected"]) for r in rows] == [
        (0, 2),  # too strict: we lose the good question
        (1, 2),  # just right
        (1, 1),  # too loose: a question with no policy gets through
    ]
    assert rows[0]["answerable_total"] == 1
    assert rows[0]["unanswerable_total"] == 2


# ---------- loading the eval file ----------


def write_cases(tmp_path, rows):
    path = tmp_path / "eval.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def good_row(**changes):
    row = {"id": "E1", "language": "en", "query": "double charge", "expected_chunk_ids": ["CARD-001-S2"]}
    return {**row, **changes}


def test_valid_eval_file_loads(tmp_path):
    cases = load_eval_cases(write_cases(tmp_path, [good_row()]), KNOWN_IDS)
    assert cases[0].expected_chunk_ids == ["CARD-001-S2"]


def test_typo_in_expected_chunk_id_is_rejected(tmp_path):
    path = write_cases(tmp_path, [good_row(expected_chunk_ids=["CARD-001-S22"])])
    with pytest.raises(EvalDataError):
        load_eval_cases(path, KNOWN_IDS)


def test_duplicate_case_id_is_rejected(tmp_path):
    with pytest.raises(EvalDataError):
        load_eval_cases(write_cases(tmp_path, [good_row(), good_row()]), KNOWN_IDS)


def test_unknown_language_is_rejected(tmp_path):
    with pytest.raises(EvalDataError):
        load_eval_cases(write_cases(tmp_path, [good_row(language="fr")]), KNOWN_IDS)


def test_blank_query_is_rejected(tmp_path):
    with pytest.raises(EvalDataError):
        load_eval_cases(write_cases(tmp_path, [good_row(query="   ")]), KNOWN_IDS)


def test_broken_json_is_rejected(tmp_path):
    path = tmp_path / "eval.json"
    path.write_text("[ not json", encoding="utf-8")
    with pytest.raises(EvalDataError):
        load_eval_cases(path, KNOWN_IDS)


# ---------- the real eval file ----------


def real_chunk_ids():
    return {c.chunk_id for p in load_policies(POLICY_FOLDER) for c in p.chunks}


def test_real_eval_file_is_valid_and_has_both_languages_and_no_policy_cases():
    cases = load_eval_cases(EVAL_FILE, real_chunk_ids())
    assert {c.language for c in cases} == {"en", "ar"}
    assert any(not c.expected_chunk_ids for c in cases)


def test_eval_questions_are_not_copied_from_the_dev_tickets():
    cases = load_eval_cases(EVAL_FILE, real_chunk_ids())
    dev_tickets = json.loads(DEV_TICKETS.read_text(encoding="utf-8"))
    dev_texts = {str(t.get("message", "")).strip().lower() for t in dev_tickets}
    assert not [c.id for c in cases if c.query.strip().lower() in dev_texts]


# ---------- running cases through the retriever (needs the database) ----------


def test_run_cases_collects_ranked_results(session, tmp_path):
    policies = load_policies(POLICY_FOLDER)
    ingest_policies(session, policies, FakeEmbedder())
    chunk = policies[0].chunks[1]
    path = write_cases(
        tmp_path,
        [good_row(query=build_embedding_text(chunk), expected_chunk_ids=[chunk.chunk_id])],
    )
    cases = load_eval_cases(path, real_chunk_ids())

    results = run_cases(PolicyRetriever(session, FakeEmbedder(), top_k=3), cases)

    assert results[0].case_id == "E1"
    assert results[0].ranked[0][0] == chunk.chunk_id
    assert len(results[0].ranked) == 3
    assert summarize(results, k_values=(1,))["recall@1"] == 1.0