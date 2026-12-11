from datetime import datetime, timezone
from typing import Any


VALID_PRIORITIES = ("Low", "Medium", "High", "Critical")

CRITICAL_KEYWORDS = ("down", "outage", "data loss", "security", "breach", "çöktü", "güvenlik", "veri kaybı")
HIGH_KEYWORDS = ("urgent", "error", "failed", "blocked", "acil", "hata", "çalışmıyor")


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


def calculate_priority(ticket: dict[str, Any], now: datetime | None = None) -> str:
    title = str(ticket.get("title") or "").lower()
    description = str(ticket.get("description") or "").lower()
    category = str(ticket.get("category") or "").lower()
    text = f"{title} {description} {category}"

    if any(word in text for word in CRITICAL_KEYWORDS):
        return "Critical"

    if any(word in text for word in HIGH_KEYWORDS) or category in ("billing", "access", "permissions"):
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