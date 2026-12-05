import copy
import re
from typing import Any

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(\+91[-\s]?)?[6-9]\d{4}[-\s]?\d{5}\b")


def scrub_text(text: str) -> str:
    cleaned = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    cleaned = PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    return cleaned


def anonymize_claim(raw_claim: dict[str, Any]) -> dict[str, Any]:
    if not raw_claim:
        return {}
    sanitized = copy.deepcopy(raw_claim)
    if "policy_holder" in sanitized:
        sanitized["policy_holder"] = "[REDACTED_NAME]"
    if "phone" in sanitized:
        sanitized["phone"] = "[REDACTED_PHONE]"
    if "email" in sanitized:
        sanitized["email"] = "[REDACTED_EMAIL]"
    if "policy_number" in sanitized:
        sanitized["policy_number"] = "[REDACTED_POLICY_ID]"
    if "remarks" in sanitized and isinstance(sanitized["remarks"], str):
        sanitized["remarks"] = scrub_text(sanitized["remarks"])
    return sanitized