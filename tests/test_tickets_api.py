import pytest
from fastapi.testclient import TestClient

from app.api.routes.tickets import get_analyzer
from app.main import app
from app.schemas.ticket import TicketClassification
from app.services.analysis import TicketAnalyzer
from app.services.classifier import ClassificationError

client = TestClient(app)

TICKET = {
    "customer_id": "C-1",
    "subject": "Card",
    "message": "Something happened with my card.",
    "channel": "chat",
}


class FakeClassifier:
    def __init__(self, result=None, error=None):
        self._result, self._error = result, error

    def classify(self, ticket):
        if self._error:
            raise self._error
        return self._result


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


def _use(classifier):
    app.dependency_overrides[get_analyzer] = lambda: TicketAnalyzer(classifier)


def test_normal_card_ticket_gets_normal_priority():
    _use(FakeClassifier(result=TicketClassification(
        categories=["card_problems"], suggested_priority="low", rationale="Declined card.",
    )))
    response = client.post("/api/v1/tickets/analyze", json=TICKET)
    assert response.status_code == 200
    body = response.json()
    assert body["priority"] == "normal"
    assert body["needs_human_review"] is False


def test_fraud_ticket_is_urgent_even_if_ai_says_low():
    _use(FakeClassifier(result=TicketClassification(
        categories=["suspicious_activity"],
        suggested_priority="low",
        risk_flags=["suspected_fraud"],
        rationale="Unknown payment.",
    )))
    body = client.post("/api/v1/tickets/analyze", json=TICKET).json()
    assert body["priority"] == "urgent"
    assert body["needs_human_review"] is True


def test_broken_ai_output_returns_safe_fallback():
    _use(FakeClassifier(error=ClassificationError("bad output")))
    response = client.post("/api/v1/tickets/analyze", json=TICKET)
    assert response.status_code == 200
    body = response.json()
    assert body["priority"] == "high"
    assert body["needs_human_review"] is True
    assert body["review_reasons"] == ["classification_failed"]


def test_empty_message_is_rejected_with_422():
    _use(FakeClassifier())
    bad_ticket = {**TICKET, "message": ""}
    response = client.post("/api/v1/tickets/analyze", json=bad_ticket)
    assert response.status_code == 422