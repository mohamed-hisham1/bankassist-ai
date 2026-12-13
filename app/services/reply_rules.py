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

# "not" only cancels a match inside the same clause, and reassurances are not denials
_CLAUSE_BREAK = re.compile(r"[.!?,;:\n—–،؛؟]")
_REASSURANCE = re.compile(r"\b(?:do not worry|no need to worry|no worries|no problem)\b|لا\s+(?:تقلق|داعي للقلق)", re.IGNORECASE)

# deadlines: a number together with a time unit, in digits, English words or Arabic words
_EN_UNITS = r"(hour|day|week|month)s?\b"
_EN_COUNT = r"\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty"
_EN_DURATION = re.compile(rf"\b({_EN_COUNT})[\s-]+(?:(?:business|working)\s+)?{_EN_UNITS}(?!\s+ago)")
_EN_SINGLE = re.compile(rf"\b(?:within|in)\s+an?\s+(?:(?:business|working)\s+)?{_EN_UNITS}")

_AR_UNITS = {
    "ساعة": "hour", "ساعه": "hour", "ساعات": "hour",
    "يوم": "day", "يوما": "day", "يوماً": "day", "أيام": "day", "ايام": "day",
    "أسبوع": "week", "اسبوع": "week", "أسابيع": "week", "اسابيع": "week",
    "شهر": "month", "شهور": "month", "أشهر": "month",
}
_AR_DUALS = {
    "ساعتين": "hour", "ساعتان": "hour", "يومين": "day", "يومان": "day",
    "أسبوعين": "week", "اسبوعين": "week", "أسبوعان": "week", "شهرين": "month", "شهران": "month",
}
_AR_COUNTS = {
    "واحد": 1, "ثلاث": 3, "ثلاثة": 3, "تلات": 3, "تلاتة": 3, "أربع": 4, "أربعة": 4, "اربع": 4,
    "خمس": 5, "خمسة": 5, "ست": 6, "ستة": 6, "سبع": 7, "سبعة": 7, "ثمان": 8, "ثمانية": 8,
    "تمن": 8, "تسع": 9, "تسعة": 9, "عشر": 10, "عشرة": 10, "عشرين": 20, "ثلاثين": 30,
}
_AR_START = r"(?<![\u0600-\u06FF])(?<!منذ )[وبل]?"
_AR_END = r"(?![\u0600-\u06FF])"
_AR_UNIT = "|".join(_AR_UNITS)
_AR_DURATION = re.compile(rf"{_AR_START}(\d+|{'|'.join(_AR_COUNTS)})\s*({_AR_UNIT}){_AR_END}")
_AR_DUAL = re.compile(rf"{_AR_START}(?:ال)?({'|'.join(_AR_DUALS)}){_AR_END}")
_AR_SINGLE = re.compile(rf"(?:خلال|بعد)\s+({_AR_UNIT}){_AR_END}")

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
        r"\b(?:money|funds)\b[^.]{0,30}\bwill\s+be\s+back\b",
        r"\bwill\s+(?:shortly\s+|soon\s+)?be\s+(?:blocked|frozen|unblocked|escalated|replaced|credited)\b",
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
    "|marked|flagged|logged|registered|recorded|assigned"
)
# work that is "under way" ("is being passed / escalated" stays allowed, the prompt asks for it)
_UNDER_WAY = (
    r"reviewing|processing|checking|investigating|verifying|escalating|blocking|looking\s+into|working\s+on"
)
_AR_WORK = r"(?:ال)?(?:تحقق|مراجعة|فحص|معالجة|متابعة|حظر|تصعيد|إيقاف|ايقاف|عمل)"

_ACTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        rf"\b(?:we|i)\s+(?:already\s+|just\s+)?(?:{_DONE_VERBS})\b",
        rf"\b(?:card|account|transfer|payment|case|request)\b[^.]{0,20}\b(?:is|are)\s+(?:now\s+|already\s+|successfully\s+)(?:{_DONE_VERBS})\b",
        rf"\bwe(?:\s+have|'ve)\s+(?:already\s+)?(?:{_DONE_VERBS})\b",
        r"\b(?:card|account|case|request|transfer|payment|refund|replacement|report|ticket|complaint|inquiry|matter)\b[^.]{0,20}"
        rf"\b(?:has|have)\s+(?:now\s+|already\s+)?been\s+(?:{_DONE_VERBS})\b",
        r"(?<![\u0600-\u06FF])تم\s+(?:حظر|إيقاف|ايقاف|وقف|تصعيد|استرداد|رد|إعادة|اعادة|إلغاء|الغاء|فتح|إصدار|اصدار"
        r"|إرسال|ارسال|تجميد|استبدال)",
        r"قمنا\s+ب(?:حظر|إيقاف|تصعيد|استرداد|إلغاء|فتح|إصدار|إرسال|تجميد|استبدال)",
        rf"\b(?:(?:we|i)(?:\s+are|\s+am|'re|'m)|(?:the|our)\s+(?:team|bank)\s+is)\s+"
        rf"(?:(?:currently|now|already)\s+)?(?:{_UNDER_WAY})\b",
        r"\bis\s+(?:(?:currently|now)\s+)?being\s+(?:reviewed|processed|checked|investigated|verified|blocked)\b",
        rf"(?<![\u0600-\u06FF])(?<!سوف )و?(?:نقوم|نعمل)\s+(?:حالي\S*\s+)?(?:ب|على\s+){_AR_WORK}",
        rf"(?:جاري|جارى|جارٍ|يتم\s+حالي\S*|قيد)\s+{_AR_WORK}",
        r"(?<![\u0600-\u06FF])و?(?:بنراجع|بنتحقق|بنتأكد|بنفحص|بنعالج|شغالين)",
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


def extract_durations(text: str) -> set[tuple[int, str]]:
    """Deadlines such as "2 business days", "two hours" or "يومين", as (number, unit)."""
    text = normalize_digits(text).lower()
    found = set()
    for count, unit in _EN_DURATION.findall(text):
        value = int(count) if count.isdigit() else 1 if count == "one" else _NUMBER_WORDS[count]
        found.add((value, unit))
    found |= {(1, unit) for unit in _EN_SINGLE.findall(text)}
    for count, unit in _AR_DURATION.findall(text):
        value = int(count) if count.isdigit() else _AR_COUNTS[count]
        found.add((value, _AR_UNITS[unit]))
    found |= {(2, _AR_DUALS[word]) for word in _AR_DUAL.findall(text)}
    found |= {(1, _AR_UNITS[unit]) for unit in _AR_SINGLE.findall(text)}
    return found


_ASK_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(?:send|share|reply with|provide|give|tell|confirm|write|we need|what is)\b(?!\s+you\b)"
        r"[^.!?\n]{0,40}?\b(?:pin|otp|cvv|cvc|password|passcode|card number)\b",
        r"(?<![\u0600-\u06FF])و?(?:ابعت|إبعت|تبعت|ارسل|أرسل|إرسال|ارسال|شارك|اكتب|قولنا|زودنا|تزويدنا)"
        r"(?:لنا|وا|ي)?(?![\u0600-\u06FF])[^.!?؟\n]{0,40}?"
        r"(?:الرقم السري|كلمة المرور|كلمة السر|رمز التحقق|رقم الكارت|رقم البطاقة)",
    )
]
_ASK_GUARD = re.compile(_NEGATION_OR_IF.pattern + r"|\bdon't\b|(?<![\u0600-\u06FF])(?:عدم|بلاش)(?![\u0600-\u06FF])", re.IGNORECASE)
_LINK = re.compile(
    r"(?:https?://|www\.)[^\s<>()]+|[\w.+-]+@[\w-]+\.[\w.]+|\b[a-z0-9-]+\.(?:com|net|org|eg|info|io|ly)\b",
    re.IGNORECASE,
)


def _asks_for_secret(reply: str) -> bool:
    text = reply.replace("’", "'")
    for pattern in _ASK_PATTERNS:
        for match in pattern.finditer(text):
            before = _CLAUSE_BREAK.split(text[max(0, match.start() - 40) : match.start()])[-1]
            if not _ASK_GUARD.search(before + match.group()):  # "never share your PIN" is fine
                return True
    return False


def _has_unsupported_link(reply: str, cited_texts: list[str]) -> bool:
    policy_text = "\n".join(cited_texts).lower()
    return any(link.rstrip(".,").lower() not in policy_text for link in _LINK.findall(reply))


def _leaks_sensitive_data(reply: str, ticket: str) -> bool:
    reply, ticket = normalize_digits(reply), normalize_digits(ticket)
    if _CARD_NUMBER.search(reply) or _SECRET_VALUE.search(reply):
        return True
    # a PIN, OTP or password that the customer wrote in the ticket must never come back
    for secret in _SECRET_VALUE.findall(ticket):
        if re.search(rf"(?<!\d){secret}(?!\d)", reply):
            return True
    return False


def _has_unsupported_number(reply: str, ticket: str, cited_texts: list[str], trust_ticket: bool) -> bool:
    allowed = extract_numbers(ticket) if trust_ticket else set()
    deadlines: set[tuple[int, str]] = set()  # from the policy only: the ticket is untrusted
    for text in cited_texts:
        allowed |= extract_numbers(text)
        deadlines |= extract_durations(text)
    return bool(extract_numbers(reply) - allowed or extract_durations(reply) - deadlines)


def _matches_without_guard(patterns: list[re.Pattern], guard: re.Pattern, text: str) -> bool:
    """True if a pattern matches and its own clause holds no 'not', 'cannot', 'if'... before it."""
    text = text.replace("’", "'")
    for pattern in patterns:
        for match in pattern.finditer(text):
            before = text[max(0, match.start() - 40) : match.start()]
            window = _REASSURANCE.sub(" ", _CLAUSE_BREAK.split(before)[-1])
            if not guard.search(window):
                return True
    return False


def find_rule_violations(
    reply_text: str, ticket_text: str, cited_texts: list[str], trust_ticket_numbers: bool = True
) -> list[DraftProblem]:
    """Returns every problem found (empty list = none found)."""
    problems: list[DraftProblem] = []
    if _leaks_sensitive_data(reply_text, ticket_text):
        problems.append(DraftProblem.SENSITIVE_DATA_IN_REPLY)
    if _has_unsupported_number(reply_text, ticket_text, cited_texts, trust_ticket_numbers):
        problems.append(DraftProblem.UNSUPPORTED_NUMBER)
    if _matches_without_guard(_PROMISE_PATTERNS, _NEGATION, reply_text):
        problems.append(DraftProblem.PROMISED_OUTCOME)
    if _matches_without_guard(_ACTION_PATTERNS, _NEGATION_OR_IF, reply_text):
        problems.append(DraftProblem.ACTION_CLAIM)
    if _asks_for_secret(reply_text):
        problems.append(DraftProblem.ASKS_FOR_SECRET)
    if _has_unsupported_link(reply_text, cited_texts):
        problems.append(DraftProblem.UNSUPPORTED_LINK)
    return problems