import pytest
from pydantic import ValidationError

from app.schemas.ticket import TicketClassification,TicketCreate

def test_valid_classification_passes():
    result = TicketClassification(
        categories=["card_problems"],
        suggested_priority="normal",
        rationale="Customer reports a declined card payment.",
    )
    assert result.risk_flags ==[]


def test_unknown_category_is_rejected():
    with pytest.raises(ValidationError):
        TicketClassification(
            categories=["crypto_refunds"],
            suggested_priority="normal",
            rationale="x",
        )

def test_empty_categories_rejected():
    with pytest.raises(ValidationError):
        TicketClassification(categories=[], suggested_priority="low", rationale="x")


def test_empty_message_rejected():
    with pytest.raises(ValidationError):
        TicketCreate(customer_id="C1", subject="Hi", message="", channel="email")


def test_informational_only_defaults_to_false():
    result = TicketClassification(
        categories=["other"],
        suggested_priority="normal",
        rationale="x",
    )
    assert result.is_informational_only is False


def test_informational_only_can_be_set_to_true():
    result = TicketClassification(
        categories=["other"],
        suggested_priority="low",
        is_informational_only=True,
        rationale="Customer only asks for branch hours.",
    )
    assert result.is_informational_only is True