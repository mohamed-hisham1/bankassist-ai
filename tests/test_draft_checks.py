from app.schemas.draft import DraftProblem, LLMDraft
from app.services.draft_checks import check_draft

ALLOWED = {"CARD-001-S2", "TR-001-S2"}


def test_good_draft_has_no_problems():
    draft = LLMDraft(reply_text="Please wait 3 business days.", cited_chunk_ids=["CARD-001-S2"])
    assert check_draft(draft, ALLOWED) == []


def test_blank_reply_is_a_problem():
    draft = LLMDraft(reply_text="   ", cited_chunk_ids=["CARD-001-S2"])
    assert check_draft(draft, ALLOWED) == [DraftProblem.EMPTY_REPLY]


def test_missing_citation_is_a_problem():
    draft = LLMDraft(reply_text="Please wait.", cited_chunk_ids=[])
    assert check_draft(draft, ALLOWED) == [DraftProblem.NO_CITATIONS]


def test_citation_that_was_never_retrieved_is_a_problem():
    draft = LLMDraft(reply_text="Please wait.", cited_chunk_ids=["FRD-001-S9"])
    assert check_draft(draft, ALLOWED) == [DraftProblem.UNKNOWN_CITATION]


def test_one_unknown_citation_among_good_ones_is_still_a_problem():
    draft = LLMDraft(reply_text="Please wait.", cited_chunk_ids=["CARD-001-S2", "FRD-001-S9"])
    assert check_draft(draft, ALLOWED) == [DraftProblem.UNKNOWN_CITATION]


def test_all_problems_are_reported_together():
    draft = LLMDraft(reply_text="", cited_chunk_ids=[])
    assert check_draft(draft, ALLOWED) == [DraftProblem.EMPTY_REPLY, DraftProblem.NO_CITATIONS]