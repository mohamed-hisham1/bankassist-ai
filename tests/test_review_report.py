import pytest

from app.schemas.draft import DraftProblem, DraftResult, DraftStatus
from app.schemas.retrieval import RetrievalResult, RetrievalStatus, RetrievedChunk
from app.schemas.ticket import Priority, TicketAnalysis, TicketCategory, TicketCreate
from app.services.review_report import format_report, format_review_block, summary_line
from scripts.review_drafts import pick_rows, review_one, search_text


def _ticket():
    return TicketCreate(customer_id="C1", subject="Double charge", message="Charged 350 EGP twice.", channel="chat")


def _analysis():
    return TicketAnalysis(
        categories=[TicketCategory.CARD_PROBLEMS],
        risk_flags=[],
        priority=Priority.NORMAL,
        Priority_reasons=["default priority"],
        needs_human_review=False,
        review_reasons=[],
        rationale="Duplicate charge.",
    )


def _chunk(chunk_id="CARD-001-S2", distance=0.2):
    return RetrievedChunk(
        chunk_id=chunk_id,
        policy_id="CARD-001",
        policy_title="Card",
        policy_version="1.0",
        section_title="Duplicate charges",
        text="Wait 3 business days.",
        distance=distance,
    )


def _result(*chunks, status=RetrievalStatus.OK):
    return RetrievalResult(query="q", status=status, chunks=list(chunks))


def _drafted():
    return DraftResult(
        status=DraftStatus.DRAFTED,
        reply_text="Please wait 3 business days.",
        cited_chunk_ids=["CARD-001-S2"],
        prompt_version="draft-v1",
        model_name="fake-model",
        latency_ms=12,
    )


def test_a_drafted_ticket_shows_reply_citations_and_distances():
    block = format_review_block(
        "DEV-004", _ticket(), _analysis(), _result(_chunk()), _result(_chunk()), _drafted()
    )
    assert "## DEV-004" in block
    assert "Charged 350 EGP twice." in block
    assert "0.200  CARD-001-S2" in block and "KEPT" in block
    assert "Please wait 3 business days." in block
    assert "Cited: CARD-001-S2" in block
    assert "Reading notes" in block


def test_no_policy_ticket_still_shows_the_nearest_distance_and_says_llm_was_not_called():
    far = _chunk("TR-001-S4", distance=0.41)
    dropped = DraftResult(
        status=DraftStatus.NEEDS_HUMAN,
        problems=[DraftProblem.NO_RELEVANT_POLICY],
        prompt_version="draft-v1",
    )
    block = format_review_block(
        "DEV-012", _ticket(), _analysis(), _result(status=RetrievalStatus.NO_RELEVANT_POLICY), _result(far), dropped
    )
    assert "0.410  TR-001-S4" in block and "cut" in block
    assert "the LLM was not called" in block
    assert "A human must handle this ticket." in block


def test_a_dropped_draft_is_shown_but_marked_never_send():
    dropped = DraftResult(
        status=DraftStatus.NEEDS_HUMAN,
        problems=[DraftProblem.UNKNOWN_CITATION],
        rejected_reply_text="We will refund you.",
        prompt_version="draft-v1",
        model_name="fake-model",
        latency_ms=9,
    )
    block = format_review_block(
        "DEV-004", _ticket(), _analysis(), _result(_chunk()), _result(_chunk()), dropped
    )
    assert "DROPPED draft (for the reviewer only, never send)" in block
    assert "We will refund you." in block
    assert "Reply:" not in block  # it must never look like a ready reply


def test_report_has_a_header_and_every_block():
    report = format_report(["## A", "## B"], "fake-model", 0.33)
    assert "tickets: 2" in report and "search cut-off: 0.33" in report
    assert "## A" in report and "## B" in report


# ---------- the script's one-ticket step, with fakes ----------


class FakeAnalyzer:
    def analyze(self, ticket):
        return _analysis()


class FakeRetriever:
    def __init__(self, result):
        self._result = result
        self.queries = []

    def search(self, query):
        self.queries.append(query)
        return self._result


class FakeDrafter:
    def __init__(self):
        self.retrieval_seen = None

    def draft(self, ticket, analysis, retrieval):
        self.retrieval_seen = retrieval
        return _drafted()


def test_review_one_feeds_the_drafter_the_cutoff_search_not_the_nearest_search():
    row = {"id": "DEV-004", "customer_id": "C1", "subject": "Double charge", "message": "Twice.", "channel": "chat"}
    kept = _result(_chunk())
    nearest = _result(_chunk(), _chunk("TR-001-S4", 0.5))
    real, seen_only, drafter = FakeRetriever(kept), FakeRetriever(nearest), FakeDrafter()

    block, summary = review_one(row, FakeAnalyzer(), real, seen_only, drafter)

    assert drafter.retrieval_seen is kept
    assert real.queries == seen_only.queries == ["Double charge\nTwice."]
    assert "## DEV-004" in block
    assert "DEV-004" in summary


def test_summary_line_formats_ticket_status_and_problems():
    draft = DraftResult(
        status=DraftStatus.NEEDS_HUMAN,
        problems=[DraftProblem.ACTION_CLAIM],
        prompt_version="draft-v1",
    )
    assert summary_line("DEV-007", draft) == "DEV-007  needs_human  action_claim"

    draft_ok = DraftResult(
        status=DraftStatus.DRAFTED,
        prompt_version="draft-v1",
    )
    assert summary_line("DEV-004", draft_ok) == "DEV-004  drafted"


def test_search_text_joins_subject_and_message():
    assert search_text(_ticket()) == "Double charge\nCharged 350 EGP twice."


def test_pick_rows_keeps_the_order_asked_and_rejects_unknown_ids():
    rows = [{"id": "A"}, {"id": "B"}, {"id": "C"}]
    assert [r["id"] for r in pick_rows(rows, ["C", "A"], use_all=False)] == ["C", "A"]
    assert len(pick_rows(rows, [], use_all=True)) == 3
    with pytest.raises(SystemExit):
        pick_rows(rows, ["Z"], use_all=False)