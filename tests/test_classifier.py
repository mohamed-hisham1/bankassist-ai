import pytest

from langchain_core.exceptions import OutputParserException

from app.schemas.ticket import TicketClassification, TicketCreate
from app.services.classifier import ClassificationError, TicketClassifier


class FakeLLM:
    def __init__(self, result=None, error=None):
        self._result, self._error = result, error

    def invoke(self, messages):
        if self._error:
            raise self._error
        return self._result


def _ticket():
    return TicketCreate(customer_id="C1", subject="Card", message="Declined today", channel="chat")


def test_valid_result_is_returned():
    expected = TicketClassification(
        categories=["card_problems"], suggested_priority="normal", rationale="Declined card."
    )
    assert TicketClassifier(FakeLLM(result=expected)).classify(_ticket()) == expected


def test_parser_failure_becomes_classification_error():
    with pytest.raises(ClassificationError):
        TicketClassifier(FakeLLM(error=OutputParserException("bad"))).classify(_ticket())