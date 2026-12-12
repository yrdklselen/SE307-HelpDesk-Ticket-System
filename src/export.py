import csv
import io
from pathlib import Path
from typing import Any, Sequence


DEFAULT_FIELDS = [
    "id",
    "title",
    "status",
    "priority",
    "category",
    "assigned_to",
    "created_at",
    "closed_at",
]


def tickets_to_csv_string(
    tickets: Sequence[dict[str, Any]],
    fields: Sequence[str] | None = None,
) -> str:
    columns = list(fields) if fields else list(DEFAULT_FIELDS)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in tickets:
        ticket = dict(row)  # sqlite3.Row'u da kabul etmek icin dict'e cevir
        writer.writerow({col: ticket.get(col, "") for col in columns})
    return buffer.getvalue()


def export_tickets_to_csv(
    tickets: Sequence[dict[str, Any]],
    output_path: str | Path,
    fields: Sequence[str] | None = None,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    csv_content = tickets_to_csv_string(tickets, fields=fields)
    path.write_text(csv_content, encoding="utf-8-sig")
    return path