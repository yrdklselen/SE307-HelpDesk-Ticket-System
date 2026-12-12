from datetime import datetime, timezone
from typing import Any


def _parse_dt(value: Any) -> datetime | None:
    """ISO metnini UTC'ye cevirir. Saat dilimi yoksa UTC kabul edilir,
    boylece naive ve aware tarihler birbirinden cikarilabilir."""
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


def _avg_minutes(pairs: list[tuple[datetime, datetime]]) -> float | None:
    if not pairs:
        return None
    diffs = [(end - start).total_seconds() / 60.0 for start, end in pairs if end >= start]
    if not diffs:
        return None
    return round(sum(diffs) / len(diffs), 2)


def calculate_ticket_statistics(tickets: list[Any]) -> dict[str, Any]:
    """tickets: dict listesi veya sqlite3.Row listesi olabilir.
    Status karsilastirmalari buyuk/kucuk harf duyarsizdir ('closed' == 'Closed')."""
    by_status: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    response_pairs: list[tuple[datetime, datetime]] = []
    resolution_pairs: list[tuple[datetime, datetime]] = []

    for row in tickets:
        ticket = dict(row)  # sqlite3.Row'da .get() yok, dict'e ceviriyoruz
        status = str(ticket.get("status") or "Unknown")
        priority = str(ticket.get("priority") or "Unknown")
        by_status[status] = by_status.get(status, 0) + 1
        by_priority[priority] = by_priority.get(priority, 0) + 1

        created_at = _parse_dt(ticket.get("created_at"))
        # Sadece gercek ilk yanit sayilir; updated_at ilk yanit DEGILDIR.
        first_response_at = _parse_dt(ticket.get("first_response_at"))
        closed_at = _parse_dt(ticket.get("closed_at"))

        if created_at and first_response_at:
            response_pairs.append((created_at, first_response_at))

        if created_at and closed_at and status.lower() == "closed":
            resolution_pairs.append((created_at, closed_at))

    return {
        "total_tickets": len(tickets),
        "by_status": by_status,
        "by_priority": by_priority,
        "avg_response_minutes": _avg_minutes(response_pairs),
        "avg_resolution_minutes": _avg_minutes(resolution_pairs),
    }
