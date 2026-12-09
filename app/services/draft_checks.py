from app.schemas.draft import DraftProblem, LLMDraft


def check_draft(draft: LLMDraft, allowed_chunk_ids: set[str]) -> list[DraftProblem]:
    """Business rules for a draft. Returns every problem found (empty list = passed)."""
    problems: list[DraftProblem] = []

    if not draft.reply_text.strip():
        problems.append(DraftProblem.EMPTY_REPLY)

    if not draft.cited_chunk_ids:
        problems.append(DraftProblem.NO_CITATIONS)

    if any(chunk_id not in allowed_chunk_ids for chunk_id in draft.cited_chunk_ids):
        problems.append(DraftProblem.UNKNOWN_CITATION)

    return problems