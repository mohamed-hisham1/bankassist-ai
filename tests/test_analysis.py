from app.schemas.ticket import Priority, TicketClassification, TicketCreate
from app.services.analysis import TicketAnalyzer
from app.services.classifier import TicketClassifier


class FakeLLM:
    def __init__(self, result=None, error=None):
        self._result, self._error = result, error

    def invoke(self, messages):
        if self._error:
            raise self._error
        return self._result


def _analyze(llm):
    ticket = TicketCreate(customer_id="C1", subject="Help", message="Something is off.", channel="chat")
    return TicketAnalyzer(TicketClassifier(llm)).analyze(ticket)


def test_urgent_without_a_risk_flag_still_needs_a_human():
    result = _analyze(FakeLLM(result=TicketClassification(
        categories=["suspicious_activity"], suggested_priority="low", rationale="x",
    )))
    assert result.priority == Priority.URGENT
    assert result.needs_human_review is True
    assert result.review_reasons == ["urgent_priority"]


def test_llm_outage_gives_the_safe_fallback():
    result = _analyze(FakeLLM(error=ConnectionError("no network")))
    assert result.priority == Priority.HIGH
    assert result.needs_human_review is True
    assert result.review_reasons == ["classification_failed"]
