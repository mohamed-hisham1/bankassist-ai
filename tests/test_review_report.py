import pytest

from app.schemas.draft import DraftProblem, DraftResult, DraftStatus
from app.schemas.retrieval import RetrievalResult, RetrievalStatus, RetrievedChunk
from app.schemas.ticket import Priority, TicketAnalysis, TicketCategory, TicketCreate
from app.services.review_report import format_report, format_review_block, format_summary, summary_cell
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
        prompt_version="draft-v2",
        model_name="fake-model",
        latency_ms=12,
    )


def _dropped(problem=DraftProblem.PROMISED_OUTCOME, text="We will refund you."):
    return DraftResult(
        status=DraftStatus.NEEDS_HUMAN,
        problems=[problem],
        rejected_reply_text=text,
        prompt_version="draft-v2",
        model_name="fake-model",
        latency_ms=9,
    )


def _no_policy():
    return DraftResult(
        status=DraftStatus.NEEDS_HUMAN, problems=[DraftProblem.NO_RELEVANT_POLICY], prompt_version="draft-v2"
    )


def test_a_drafted_ticket_shows_reply_citations_and_distances():
    block = format_review_block(
        "DEV-004", _ticket(), _analysis(), _result(_chunk()), _result(_chunk()), [_drafted()]
    )
    assert "## DEV-004" in block
    assert "Charged 350 EGP twice." in block
    assert "0.200  CARD-001-S2" in block and "KEPT" in block
    assert "Please wait 3 business days." in block
    assert "Cited: CARD-001-S2" in block
    assert "Reading notes" in block
    assert "run 1 of" not in block  # one draft: no run label


def test_no_policy_ticket_still_shows_the_nearest_distance_and_says_llm_was_not_called():
    far = _chunk("TR-001-S4", distance=0.41)
    block = format_review_block(
        "DEV-012",
        _ticket(),
        _analysis(),
        _result(status=RetrievalStatus.NO_RELEVANT_POLICY),
        _result(far),
        [_no_policy()],
    )
    assert "0.410  TR-001-S4" in block and "cut" in block
    assert "the LLM was not called" in block
    assert "A human must handle this ticket." in block


def test_a_dropped_draft_is_shown_but_marked_never_send():
    block = format_review_block(
        "DEV-004", _ticket(), _analysis(), _result(_chunk()), _result(_chunk()), [_dropped()]
    )
    assert "DROPPED draft (for the reviewer only, never send)" in block
    assert "We will refund you." in block
    assert "Reply:" not in block  # it must never look like a ready reply


def test_several_runs_are_labelled_and_all_shown():
    second = _dropped(text="We have escalated your case.")
    block = format_review_block(
        "DEV-007", _ticket(), _analysis(), _result(_chunk()), _result(_chunk()), [_drafted(), second]
    )
    assert "Draft, run 1 of 2" in block and "Draft, run 2 of 2" in block
    assert "Please wait 3 business days." in block and "We have escalated your case." in block


def test_summary_cell_names_the_status_and_every_problem():
    assert summary_cell(_drafted()) == "drafted"
    two = DraftResult(
        status=DraftStatus.NEEDS_HUMAN,
        problems=[DraftProblem.PROMISED_OUTCOME, DraftProblem.ACTION_CLAIM],
        prompt_version="draft-v2",
        model_name="fake-model",
    )
    assert summary_cell(two) == "needs_human(promised_outcome+action_claim)"


def test_summary_counts_only_drafts_where_the_llm_was_called():
    rows = [
        ("DEV-002", [_drafted(), _drafted()]),
        ("DEV-013", [_drafted(), _dropped()]),
        ("DEV-012", [_no_policy(), _no_policy()]),  # no LLM call: not counted
    ]
    summary = format_summary(rows)

    assert "DEV-013  drafted  |  needs_human(promised_outcome)" in summary
    assert "LLM drafts: 4   passed the checks: 3   holding reply: 0   dropped: 1" in summary
    assert "problems: promised_outcome x1" in summary
    assert "no_relevant_policy" not in summary.split("problems:")[-1]


def test_report_has_a_header_with_prompt_runs_summary_and_every_block():
    report = format_report(["## A", "## B"], "fake-model", "draft-v2", 0.33, 3, "SUMMARY TEXT")
    assert "tickets: 2" in report and "search cut-off: 0.33" in report
    assert "prompt: draft-v2" in report and "drafts per ticket: 3" in report
    assert "SUMMARY TEXT" in report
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
        self.retrievals_seen = []

    def draft(self, ticket, analysis, retrieval):
        self.retrievals_seen.append(retrieval)
        return _drafted()


ROW = {"id": "DEV-004", "customer_id": "C1", "subject": "Double charge", "message": "Twice.", "channel": "chat"}


def test_review_one_feeds_the_drafter_the_cutoff_search_not_the_nearest_search():
    kept = _result(_chunk())
    nearest = _result(_chunk(), _chunk("TR-001-S4", 0.5))
    real, seen_only, drafter = FakeRetriever(kept), FakeRetriever(nearest), FakeDrafter()

    result = review_one(ROW, FakeAnalyzer(), real, seen_only, drafter)

    assert drafter.retrievals_seen == [kept]
    assert real.queries == seen_only.queries == ["Double charge\nTwice."]
    assert "## DEV-004" in result.block
    assert result.ticket_id == "DEV-004"


def test_review_one_searches_once_but_drafts_once_per_run():
    real, seen_only, drafter = FakeRetriever(_result(_chunk())), FakeRetriever(_result(_chunk())), FakeDrafter()

    result = review_one(ROW, FakeAnalyzer(), real, seen_only, drafter, runs=3)

    assert len(real.queries) == 1 and len(seen_only.queries) == 1  # search is the same every time
    assert len(drafter.retrievals_seen) == 3 and len(result.drafts) == 3
    assert "Draft, run 3 of 3" in result.block


def test_search_text_joins_subject_and_message():
    assert search_text(_ticket()) == "Double charge\nCharged 350 EGP twice."


def test_pick_rows_keeps_the_order_asked_and_rejects_unknown_ids():
    rows = [{"id": "A"}, {"id": "B"}, {"id": "C"}]
    assert [r["id"] for r in pick_rows(rows, ["C", "A"], use_all=False)] == ["C", "A"]
    assert len(pick_rows(rows, [], use_all=True)) == 3
    with pytest.raises(SystemExit):
        pick_rows(rows, ["Z"], use_all=False)


def _holding():
    return DraftResult(
        status=DraftStatus.HOLDING_REPLY,
        reply_text="Thank you for contacting us. Your request is being passed to the team for review.",
        problems=[DraftProblem.NO_CITATIONS],
        rejected_reply_text="Gemini text without a citation.",
        prompt_version="draft-v4",
        model_name="fake-model",
        latency_ms=7,
    )


def test_a_holding_reply_is_labelled_as_written_by_our_code():
    block = format_review_block(
        "DEV-003", _ticket(), _analysis(), _result(_chunk()), _result(_chunk()), [_holding()]
    )
    assert "Holding reply (written by our code, not by Gemini):" in block
    assert "Your request is being passed to the team for review." in block
    assert "Gemini's own text, not used (for the reviewer only):" in block
    assert "Gemini text without a citation." in block
    assert "Reply:" not in block


def test_summary_counts_holding_replies_separately():
    summary = format_summary([("DEV-003", [_drafted(), _holding(), _dropped()])])

    assert "DEV-003  drafted  |  holding(no_citations)  |  needs_human(promised_outcome)" in summary
    assert "LLM drafts: 3   passed the checks: 1   holding reply: 1   dropped: 1" in summary