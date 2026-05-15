import re


SAFE_FILENAME_PATTERN = re.compile(r"[^A-Za-z0-9._-]+")


def normalize_phone_number(phone_number: str) -> str:
    digits = re.sub(r"\D", "", phone_number or "")
    if not digits:
        return ""

    if phone_number.strip().startswith("+"):
        return f"+{digits}"

    if len(digits) == 10:
        return f"+1{digits}"

    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"

    return f"+{digits}" if len(digits) > 10 else digits


def sanitize_filename(filename: str) -> str:
    cleaned = SAFE_FILENAME_PATTERN.sub("_", filename.strip() or "document")
    return cleaned.strip("._") or "document"

