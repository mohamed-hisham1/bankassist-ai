"""Hide secrets in customer text before it leaves our system (LLM or embedding call)."""
import re

# 1:1 character mapping, so positions in the translated text match the original
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

_CARD_OR_ID = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")  # 13 to 19 digits
_NUMERIC_SECRET = re.compile(
    r"(?:(?<![a-z])(?:pin|otp|cvv|cvc|passcode|password)(?![a-z])|الرقم السري|كلمة المرور|كلمة السر|رمز التحقق)"
    r"[^0-9\n]{0,15}(\d{3,})",
    re.IGNORECASE,
)
_TEXT_PASSWORD = re.compile(
    r"(?:(?<![a-z])(?:password|passcode)(?![a-z])|كلمة المرور|كلمة السر)\s*(?:is\s+|:\s*|=\s*|هي\s+)(\S+)",
    re.IGNORECASE,
)


def mask_secrets(text: str) -> str:
    searchable = text.translate(_DIGITS)
    spans = [(m.start(), m.end(), "[CARD_OR_ID]") for m in _CARD_OR_ID.finditer(searchable)]
    for pattern in (_NUMERIC_SECRET, _TEXT_PASSWORD):
        spans += [(m.start(1), m.end(1), "[SECRET]") for m in pattern.finditer(searchable)]

    result, position = [], 0
    for start, end, label in sorted(spans):
        if start >= position:  # skip overlaps
            result += [text[position:start], label]
            position = end
    return "".join(result) + text[position:]


def contains_secret(text: str) -> bool:
    return mask_secrets(text) != text