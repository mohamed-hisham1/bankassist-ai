import re

from app.schemas.draft import DraftProblem

# Arabic-Indic (٠-٩) and Eastern Arabic-Indic (۰-۹) digits -> 0-9
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

_NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "ninety": 90, "hundred": 100, "thousand": 1000,
}  # "one" is left out on purpose: "one purchase", "no one" are not amounts

_EN_SECRET = r"(?<![A-Za-z])(?:pin|otp|cvv|cvc|password|passcode)(?![A-Za-z])"
_AR_SECRET = r"(?:الرقم السري|كلمة المرور|كلمة السر|رمز التحقق)"
_CARD_NUMBER = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")  # 13 to 19 digits
_SECRET_VALUE = re.compile(rf"(?:{_EN_SECRET}|{_AR_SECRET})[^0-9\n]{{0,15}}(\d{{3,}})", re.IGNORECASE)

_NEGATION = re.compile(
    r"\b(?:cannot|can't|can not|won't|will not|not|never|unable|no)\b"
    r"|(?<![\u0600-\u06FF])(?:لا|لن|غير)(?![\u0600-\u06FF])",
    re.IGNORECASE,
)
_NEGATION_OR_IF = re.compile(_NEGATION.pattern + r"|\b(?:if|whether)\b", re.IGNORECASE)

_RESULT_VERBS = (
    "refunded|reversed|returned|credited|reimbursed|resolved|fixed|approved|restored|recovered"
)
_PROMISE_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(?:we|the bank|the team)(?:\s+will|'ll|\s+shall)\s+(?:definitely\s+|certainly\s+|surely\s+)?"
        r"(?:refund|reverse|return|credit|reimburse|recover|compensate|fix|resolve|unblock|restore|approve"
        r"|get\s+your\s+money)",
        r"\byou(?:\s+will|'ll)\s+(?:definitely\s+|certainly\s+)?(?:be\s+)?"
        r"(?:refunded|reimbursed|compensated|repaid|get\s+(?:your\s+money|a\s+refund|the\s+money))",
        rf"\b(?:will|shall)\s+(?:definitely\s+|certainly\s+)?be\s+(?:{_RESULT_VERBS})\b",
        r"\b(?:money|funds|transfer|payment|amount)\b[^.]{0,30}\bwill\s+(?:definitely\s+)?"
        r"(?:arrive|reach|return|come back)",
        r"\bguarantee[ds]?\b",
        r"\bwe\s+promise\b",
        r"سيتم\s+(?:استرداد|رد|إعادة|اعادة|تعويض)",
        r"سنقوم\s+ب?(?:استرداد|رد|إعادة|اعادة|تعويض)",
        r"(?:هنرجع|هنعيد|هنرد|هنسترد)",
        r"(?:نضمن|مضمون|ضمان)",
    )
]

_DONE_VERBS = (
    "blocked|escalated|refunded|reversed|opened|sent|issued|processed|cancel(?:l)?ed|replaced"
    "|updated|approved|resolved|credited|frozen|unblocked|fixed"
)
_ACTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        rf"\bwe(?:\s+have|'ve)\s+(?:already\s+)?(?:{_DONE_VERBS})\b",
        r"\b(?:card|account|case|request|transfer|payment|refund|replacement)\b[^.]{0,20}"
        rf"\b(?:has|have)\s+(?:now\s+|already\s+)?been\s+(?:{_DONE_VERBS})\b",
        r"(?<![\u0600-\u06FF])تم\s+(?:حظر|إيقاف|ايقاف|وقف|تصعيد|استرداد|رد|إعادة|اعادة|إلغاء|الغاء|فتح|إصدار|اصدار"
        r"|إرسال|ارسال|تجميد|استبدال)",
        r"قمنا\s+ب(?:حظر|إيقاف|تصعيد|استرداد|إلغاء|فتح|إصدار|إرسال|تجميد|استبدال)",
    )
]


def normalize_digits(text: str) -> str:
    """Arabic digits become 0-9, and 5,000 becomes 5000, so one rule works for both languages."""
    text = text.translate(_DIGITS)
    return re.sub(r"(?<=\d)[,٬](?=\d{3}(?!\d))", "", text)


def extract_numbers(text: str) -> set[str]:
    """Every number in the text, written with digits or with a simple English word."""
    text = normalize_digits(text).lower()
    found = set(re.findall(r"\d+(?:\.\d+)?", text))
    for word, value in _NUMBER_WORDS.items():
        if re.search(rf"\b{word}\b", text):
            found.add(str(value))
    return found


def _leaks_sensitive_data(reply: str, ticket: str) -> bool:
    reply, ticket = normalize_digits(reply), normalize_digits(ticket)
    if _CARD_NUMBER.search(reply) or _SECRET_VALUE.search(reply):
        return True
    # a PIN, OTP or password that the customer wrote in the ticket must never come back
    for secret in _SECRET_VALUE.findall(ticket):
        if re.search(rf"(?<!\d){secret}(?!\d)", reply):
            return True
    return False


def _has_unsupported_number(reply: str, ticket: str, cited_texts: list[str]) -> bool:
    allowed = extract_numbers(ticket)
    for text in cited_texts:
        allowed |= extract_numbers(text)
    return bool(extract_numbers(reply) - allowed)


def _matches_without_guard(patterns: list[re.Pattern], guard: re.Pattern, text: str) -> bool:
    """True if a pattern matches and the 40 characters before it hold no 'not', 'cannot', 'if'..."""
    text = text.replace("’", "'")
    for pattern in patterns:
        for match in pattern.finditer(text):
            window = text[max(0, match.start() - 40) : match.start()]
            if not guard.search(window):
                return True
    return False


def find_rule_violations(reply_text: str, ticket_text: str, cited_texts: list[str]) -> list[DraftProblem]:
    """The first rule-based checks. Returns every problem found (empty list = none found).

    cited_texts are the texts of the policy sections the draft cited. Numbers are allowed only
    if they appear in one of those, or in the ticket itself.
    """
    problems: list[DraftProblem] = []
    if _leaks_sensitive_data(reply_text, ticket_text):
        problems.append(DraftProblem.SENSITIVE_DATA_IN_REPLY)
    if _has_unsupported_number(reply_text, ticket_text, cited_texts):
        problems.append(DraftProblem.UNSUPPORTED_NUMBER)
    if _matches_without_guard(_PROMISE_PATTERNS, _NEGATION, reply_text):
        problems.append(DraftProblem.PROMISED_OUTCOME)
    if _matches_without_guard(_ACTION_PATTERNS, _NEGATION_OR_IF, reply_text):
        problems.append(DraftProblem.ACTION_CLAIM)
    return problems