import re
from datetime import datetime, timezone
from typing import Any


VALID_PRIORITIES = ("Low", "Medium", "High", "Critical")

CRITICAL_KEYWORDS = ("down", "outage", "data loss", "security", "breach", "çöktü", "güvenlik", "veri kaybı")
HIGH_KEYWORDS = ("urgent", "error", "failed", "blocked", "acil", "hata", "çalışmıyor")


def _whole_word_pattern(keywords: tuple[str, ...]) -> re.Pattern[str]:
    """A regex that finds any keyword as a whole word.

    (?<!\\w) and (?!\\w) mean "no letter or digit directly before/after", so
    "down" matches "Server is down." but not "download". Python's \\w also
    covers Turkish letters such as ç, ğ, ı, ö, ş, ü.
    """
    alternatives = "|".join(re.escape(keyword) for keyword in keywords)
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)")


CRITICAL_PATTERN = _whole_word_pattern(CRITICAL_KEYWORDS)
HIGH_PATTERN = _whole_word_pattern(HIGH_KEYWORDS)


def _parse_timestamp(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _lowercase_variants(text: str) -> tuple[str, ...]:
    """Lowercase text for keyword matching, for English and Turkish.

    str.lower() turns "İ" into "i" + a combining dot and "I" into "i", so
    "ACİL" or "KAYBI" would never match "acil" or "kaybı". Capital "I" is
    "i" in English but "ı" in Turkish, so both readings are returned.
    """
    text = text.replace("İ", "i")
    return text.lower(), text.replace("I", "ı").lower()


def calculate_priority(ticket: dict[str, Any], now: datetime | None = None) -> str:
    category = str(ticket.get("category") or "").lower()
    raw_text = " ".join(str(ticket.get(key) or "") for key in ("title", "description", "category"))
    texts = _lowercase_variants(raw_text)

    def contains_any(pattern: re.Pattern[str]) -> bool:
        return any(pattern.search(text) for text in texts)

    if contains_any(CRITICAL_PATTERN):
        return "Critical"

    if contains_any(HIGH_PATTERN) or category in ("billing", "access", "permissions"):
        return "High"

    created_dt = _parse_timestamp(ticket.get("created_at"))
    if created_dt is not None:
        ref_now = _parse_timestamp(now) if now is not None else datetime.now(timezone.utc)
        if ref_now is not None:
            age_hours = (ref_now - created_dt).total_seconds() / 3600.0
            if age_hours >= 48:
                return "High"
            if age_hours >= 24:
                return "Medium"

    return "Low"