from datetime import datetime
from typing import Any


def _parse_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _avg_minutes(pairs: list[tuple[datetime, datetime]]) -> float | None:
    if not pairs:
        return None
    diffs = [(end - start).total_seconds() / 60.0 for start, end in pairs if end >= start]
    if not diffs:
        return None
    return round(sum(diffs) / len(diffs), 2)


def calculate_ticket_statistics(tickets: list[dict[str, Any]]) -> dict[str, Any]:
    by_status: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    response_pairs: list[tuple[datetime, datetime]] = []
    resolution_pairs: list[tuple[datetime, datetime]] = []

    for ticket in tickets:
        status = str(ticket.get("status") or "Unknown")
        priority = str(ticket.get("priority") or "Unknown")
        by_status[status] = by_status.get(status, 0) + 1
        by_priority[priority] = by_priority.get(priority, 0) + 1

        created_at = _parse_dt(ticket.get("created_at"))
        first_response_at = _parse_dt(ticket.get("first_response_at") or ticket.get("updated_at"))
        closed_at = _parse_dt(ticket.get("closed_at") or ticket.get("resolved_at"))

        if created_at and first_response_at and status != "Open":
            response_pairs.append((created_at, first_response_at))

        if created_at and closed_at and status in ("Closed", "Resolved"):
            resolution_pairs.append((created_at, closed_at))

    return {
        "total_tickets": len(tickets),
        "by_status": by_status,
        "by_priority": by_priority,
        "avg_response_minutes": _avg_minutes(response_pairs),
        "avg_resolution_minutes": _avg_minutes(resolution_pairs),
    }
