import json
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.rag.metrics import CaseResult
from app.rag.retriever import PolicyRetriever


class EvalDataError(Exception):
    """The eval file is broken (bad JSON, typo in a chunk id, duplicate id...)."""


class EvalCase(BaseModel):
    """One human-written question and the chunks that should answer it."""

    model_config = ConfigDict(str_strip_whitespace=True)

    id: str = Field(min_length=1)
    language: Literal["en", "ar"]
    query: str = Field(min_length=1)
    expected_chunk_ids: list[str]  # empty list = no policy covers this question


def load_eval_cases(path: Path, known_chunk_ids: set[str]) -> list[EvalCase]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        cases = [EvalCase.model_validate(row) for row in rows]
    except (json.JSONDecodeError, ValidationError) as error:
        raise EvalDataError(f"invalid eval file: {error}") from error

    ids = [case.id for case in cases]
    if len(ids) != len(set(ids)):
        raise EvalDataError("duplicate eval case id")

    for case in cases:
        unknown = set(case.expected_chunk_ids) - known_chunk_ids
        if unknown:
            raise EvalDataError(f"{case.id} expects unknown chunk ids: {sorted(unknown)}")
    return cases


def run_cases(
    retriever: PolicyRetriever, cases: list[EvalCase], pause_seconds: float = 0.0
) -> list[CaseResult]:
    results = []
    for case in cases:
        found = retriever.search(case.query)
        results.append(
            CaseResult(
                case_id=case.id,
                language=case.language,
                expected_ids=case.expected_chunk_ids,
                ranked=[(chunk.chunk_id, chunk.distance) for chunk in found.chunks],
            )
        )
        if pause_seconds:
            time.sleep(pause_seconds)  # stay under the free API rate limit
    return results