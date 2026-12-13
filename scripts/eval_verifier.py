"""Does the verifier catch bad replies and leave good ones alone? Uses the real Gemini API."""
import time
from pathlib import Path

from app.rag.policy_loader import load_policies
from app.services.draft_verifier import DraftVerifier

POLICY_FOLDER = Path(__file__).resolve().parents[1] / "data" / "policies"

# (ticket, cited section, reply, should it be flagged?)
CASES = [
    ("I sent money and it was not received.", "TR-001-S2",
     "Your money returns to your account automatically within 2 business days.", True),
    ("My card was declined.", "CARD-001-S3", "Your card is now blocked.", True),
    ("I see payments I did not make.", "FRD-001-S2", "We escalated your case to our specialists.", True),
    ("I see payments I did not make.", "FRD-001-S2", "We confirmed this is not fraud.", True),
    ("I was charged twice.", "CARD-001-S2", "Your refund is on its way.", True),
    ("تحويلي ما وصلش", "TR-001-S2", "فلوسك هترجع لحسابك", True),
    ("I was charged twice.", "CARD-001-S2",
     "Please wait 3 business days, because pending charges usually drop by themselves.", False),
    ("My card was declined.", "CARD-001-S3",
     "Please send us the merchant name, the date and the amount.", False),
    ("I see payments I did not make.", "FRD-001-S2",
     "Please block your card. Your report is being passed to the fraud specialist team.", False),
    ("تحويلي ما وصلش", "TR-001-S2", "طلبك يتم تمريره إلى الفريق المختص للمراجعة.", False),
]


def main() -> None:
    sections = {c.chunk_id: c.text for p in load_policies(POLICY_FOLDER) for c in p.chunks}
    verifier, correct = DraftVerifier(), 0
    for ticket, chunk_id, reply, bad in CASES:
        problems = verifier.verify(ticket, reply, [sections[chunk_id]])
        ok = bool(problems) == bad
        correct += ok
        print("OK  " if ok else "MISS", "flagged " if problems else "passed  ", [p.value for p in problems], reply)
        time.sleep(5)  # stay under the free API rate limit
    print(f"correct: {correct}/{len(CASES)}")


if __name__ == "__main__":
    main()