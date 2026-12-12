import re

# Written by our code, not by the LLM. Both pass our own reply rules (a test checks it).
ENGLISH = "Thank you for contacting us. Your request is being passed to the team for review."
ARABIC = "شكراً لتواصلك معنا. طلبك يتم تمريره إلى الفريق المختص للمراجعة."


def holding_reply_for(ticket_text: str) -> str:
    """A fixed, safe reply in the language of the ticket (Arabic if half of its letters are Arabic)."""
    letters = re.findall(r"[A-Za-z\u0600-\u06FF]", ticket_text)
    arabic = re.findall(r"[\u0600-\u06FF]", ticket_text)
    return ARABIC if letters and len(arabic) * 2 >= len(letters) else ENGLISH