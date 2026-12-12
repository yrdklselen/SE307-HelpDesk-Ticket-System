"""Dashboard data preparation (Selenur).

This module only READS data. It turns tickets and activity logs into simple
dictionaries and lists that templates/dashboard.html can display.

Permission filtering happens first, on the server:
    get_visible_tickets() / get_visible_logs() already return only what the
    user may see (requesters: their own tickets, agents/admins: everything).
All statistics are then calculated from that filtered data only.
"""
from datetime import datetime, timezone

from database import get_connection
from src.activity_log import get_visible_logs
from src.statistics import _parse_dt, calculate_ticket_statistics
from src.tickets import VALID_PRIORITIES, VALID_STATUSES, get_visible_tickets

STATUS_LABELS = {"open": "Open", "in_progress": "In Progress", "closed": "Closed"}
PRIORITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}

# How each stored action value is shown in the activity feed.
ACTION_DETAILS = {
    "ticket_created": {"label": "Ticket created", "icon": "plus"},
    "ticket_assigned": {"label": "Ticket assigned", "icon": "user"},
    "status_changed": {"label": "Status changed", "icon": "refresh"},
    "priority_changed": {"label": "Priority updated", "icon": "flag"},
    "comment_added": {"label": "Comment added", "icon": "chat"},
    "ticket_updated": {"label": "Ticket updated", "icon": "tickets"},
}

# Oldest possible date, used when a timestamp is missing so sorting never fails.
_OLDEST = datetime.min.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- small helpers

def percent(part, total):
    """Percentage rounded to a whole number. Returns 0 when total is 0 (no division by zero)."""
    if total == 0:
        return 0
    return round(part * 100 / total)


def format_minutes(minutes):
    """45 -> '45 min', 135 -> '2h 15m', 1620 -> '1d 3h'. None -> None (no data)."""
    if minutes is None:
        return None
    minutes = int(round(minutes))
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours}h {minutes}m" if minutes else f"{hours}h"
    days, hours = divmod(hours, 24)
    return f"{days}d {hours}h" if hours else f"{days}d"


def _newest_first_key(row):
    """Sort key: timestamp first, then ID, so rows with equal times keep a fixed order."""
    return (_parse_dt(row["created_at"]) or _OLDEST, row["id"])


def get_usernames():
    """{user_id: username}. Read-only; never selects password hashes."""
    connection = get_connection()
    try:
        rows = connection.execute("SELECT id, username FROM users").fetchall()
    finally:
        connection.close()
    return {row["id"]: row["username"] for row in rows}


# ---------------------------------------------------------------- calculations

def get_ticket_summary(stats):
    """Counts and percentages for the four KPI cards, from calculate_ticket_statistics()."""
    total = stats["total_tickets"]
    summary = {"total": total}
    for status in VALID_STATUSES:
        count = stats["by_status"].get(status, 0)
        summary[status] = {"count": count, "percent": percent(count, total)}
    return summary


def get_status_chart(summary):
    """Segments for the SVG donut chart.

    The circle's circumference is 100 units, so a segment's length is simply its
    percentage. Each segment starts where the previous one ended.
    """
    segments = []
    total = summary["total"]
    start = 0.0
    for status in VALID_STATUSES:
        count = summary[status]["count"]
        exact_percent = count * 100 / total if total else 0
        segments.append({
            "status": status,
            "label": STATUS_LABELS[status],
            "count": count,
            "percent": summary[status]["percent"],
            "length": round(exact_percent, 3),
            # SVG circles start at 3 o'clock; offset 25 moves the start to 12 o'clock.
            "offset": round(25 - start, 3),
        })
        start += exact_percent
    return segments


def get_priority_distribution(stats):
    """One row per priority, from most to least urgent, for the bar chart."""
    total = stats["total_tickets"]
    rows = []
    for priority in reversed(VALID_PRIORITIES):  # critical, high, medium, low
        count = stats["by_priority"].get(priority, 0)
        rows.append({
            "priority": priority,
            "label": PRIORITY_LABELS[priority],
            "count": count,
            "percent": percent(count, total),
        })
    return rows


def get_recent_tickets(tickets, limit=5):
    """The newest tickets, newest first."""
    return sorted(tickets, key=_newest_first_key, reverse=True)[:limit]


def get_recent_activity(logs, tickets, usernames, limit=5):
    """The newest activity records as readable dictionaries, newest first."""
    titles = {ticket["id"]: ticket["title"] for ticket in tickets}
    recent = []
    for log in sorted(logs, key=_newest_first_key, reverse=True)[:limit]:
        details = ACTION_DETAILS.get(log["action"], ACTION_DETAILS["ticket_updated"])
        if log["action"] == "status_changed":
            change = STATUS_LABELS.get(log["new_value"], log["new_value"])
        elif log["action"] == "priority_changed":
            change = PRIORITY_LABELS.get(log["new_value"], log["new_value"])
        else:
            change = None
        recent.append({
            "action": log["action"],
            "label": details["label"],
            "icon": details["icon"],
            "change": change,
            "username": usernames.get(log["user_id"], "System"),
            "ticket_id": log["ticket_id"],
            "ticket_title": titles.get(log["ticket_id"], ""),
            "created_at": log["created_at"],
        })
    return recent


def get_assignment_counts(tickets, agent_id):
    """How many tickets are assigned to this agent (all, and not yet closed)."""
    total = 0
    active = 0
    for ticket in tickets:
        if ticket["assigned_to"] == agent_id:
            total += 1
            if ticket["status"] != "closed":
                active += 1
    return {"total": total, "active": active}


def count_unassigned_open(tickets):
    return sum(1 for t in tickets if t["assigned_to"] is None and t["status"] != "closed")


def get_operations_breakdown(logs):
    """Admin overview: how many times each kind of operation was recorded."""
    counts = {action: 0 for action in ACTION_DETAILS}
    for log in logs:
        if log["action"] in counts:
            counts[log["action"]] += 1
    return [{"label": ACTION_DETAILS[action]["label"], "icon": ACTION_DETAILS[action]["icon"],
             "count": count} for action, count in counts.items() if action != "ticket_updated"]


# ---------------------------------------------------------------- main entry point

def get_dashboard_data(user_id, role):
    """Everything the dashboard needs for one user, already filtered by permission."""
    tickets = get_visible_tickets(user_id)   # requester -> own tickets only
    logs = get_visible_logs(user_id)         # requester -> logs of own tickets only
    stats = calculate_ticket_statistics(tickets)
    summary = get_ticket_summary(stats)

    data = {
        "summary": summary,
        "status_chart": get_status_chart(summary),
        "priority_rows": get_priority_distribution(stats),
        "avg_response": format_minutes(stats["avg_response_minutes"]),
        "avg_resolution": format_minutes(stats["avg_resolution_minutes"]),
        "recent_tickets": get_recent_tickets(tickets),
        "recent_activity": get_recent_activity(logs, tickets, get_usernames()),
        "assignments": None,
        "unassigned_open": None,
        "operations": None,
    }
    if role == "agent":
        data["assignments"] = get_assignment_counts(tickets, user_id)
    if role in ("agent", "admin"):
        data["unassigned_open"] = count_unassigned_open(tickets)
    if role == "admin":
        data["operations"] = get_operations_breakdown(logs)
    return data
