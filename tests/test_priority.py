import pytest

from app.schemas.ticket import Priority, TicketClassification
from app.services.priority import decide_priority


def _classification(categories, flags=(), suggested="normal", informational=False):
    return TicketClassification(
        categories=list(categories),
        suggested_priority=suggested,
        risk_flags=list(flags),
        is_informational_only=informational,
        rationale="test",
    )


@pytest.mark.parametrize("suggested", ["low", "normal", "high", "urgent"])
def test_suggested_priority_never_changes_the_result(suggested):
    result = decide_priority(_classification(["card_problems"], suggested=suggested))
    assert result.priority == Priority.NORMAL


def test_suspected_fraud_flag_is_urgent_even_if_llm_says_low():
    result = decide_priority(
        _classification(["suspicious_activity"], ["suspected_fraud"], suggested="low")
    )
    assert result.priority == Priority.URGENT
    assert "possible fraud" in result.reasons


def test_suspicious_activity_category_alone_is_urgent():
    result = decide_priority(_classification(["suspicious_activity"]))
    assert result.priority == Priority.URGENT


def test_lost_card_with_injection_attempt_is_still_urgent():
    result = decide_priority(
        _classification(["card_problems"], ["lost_or_stolen_card", "prompt_injection_attempt"])
    )
    assert result.priority == Priority.URGENT
    assert result.reasons == ["card lost or stolen"]


def test_every_rule_that_reached_the_top_is_listed_as_a_reason():
    result = decide_priority(
        _classification(["suspicious_activity"], ["suspected_fraud", "lost_or_stolen_card"])
    )
    assert result.reasons == ["possible fraud", "card lost or stolen"]


def test_missing_information_alone_does_not_change_priority():
    result = decide_priority(_classification(["other"], ["missing_information"]))
    assert result.priority == Priority.NORMAL


def test_informational_only_ticket_is_low():
    result = decide_priority(_classification(["other"], informational=True))
    assert result.priority == Priority.LOW
    assert result.reasons == ["informational question only"]


def test_informational_flag_cannot_hide_a_fraud_flag():
    result = decide_priority(
        _classification(["other"], ["suspected_fraud"], informational=True)
    )
    assert result.priority == Priority.URGENT


def test_informational_flag_cannot_hide_the_suspicious_activity_category():
    result = decide_priority(_classification(["suspicious_activity"], informational=True))
    assert result.priority == Priority.URGENT


def test_informational_ticket_with_injection_attempt_is_not_low():
    result = decide_priority(
        _classification(["other"], ["prompt_injection_attempt"], informational=True)
    )
    assert result.priority == Priority.NORMAL