import pytest

from app.services.holding_reply import ARABIC, ENGLISH, holding_reply_for
from app.services.reply_rules import find_rule_violations


def test_english_ticket_gets_the_english_reply():
    assert holding_reply_for("Transfer not received\nI sent 5,000 EGP yesterday.") == ENGLISH


def test_arabic_ticket_gets_the_arabic_reply_even_with_arabic_digits():
    assert holding_reply_for("تحويل\nحولت ٢٠٠٠ جنيه لصاحبي من امبارح") == ARABIC


def test_mostly_english_ticket_with_one_arabic_word_stays_english():
    assert holding_reply_for("Please help me with my card, شكرا") == ENGLISH


def test_empty_text_falls_back_to_english():
    assert holding_reply_for("") == ENGLISH


@pytest.mark.parametrize("reply", [ENGLISH, ARABIC])
def test_our_own_holding_replies_pass_our_own_reply_rules(reply):
    assert find_rule_violations(reply, "", []) == []