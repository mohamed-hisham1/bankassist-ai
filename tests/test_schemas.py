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
        