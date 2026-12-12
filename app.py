"""HelpDesk - Flask web application (SE307).

Run with:  python app.py

Environment variables (all optional):
    HELPDESK_SECRET_KEY  secret used to sign the session cookie
    HELPDESK_DB_PATH     path to the SQLite database file to use
    FLASK_DEBUG          set to "1" to enable debug mode (off by default)
"""
import os
import secrets
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import (
    Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for,
)

import database
from src.activity_log import get_logs_for_user
from src.comments import add_comment, get_comments_for_user
from src.dashboard import get_dashboard_data
from src.export import tickets_to_csv_string
from src.tickets import (
    ALLOWED_TRANSITIONS, VALID_CATEGORIES, VALID_PRIORITIES, VALID_STATUSES,
    assign_ticket, create_ticket, get_all_tickets, get_ticket_for_user,
    update_ticket_priority, update_ticket_status,
)
from src.users import (
    authenticate_user, create_user, deactivate_user, get_user_by_id, get_user_by_username,
)

# Optionally point the existing database module at another file (e.g. a demo DB).
# database.py itself is not modified; we only change which file it opens.
if os.environ.get("HELPDESK_DB_PATH"):
    database.DB_PATH = Path(os.environ["HELPDESK_DB_PATH"]).resolve()

app = Flask(__name__)

# Without a configured key a random one is generated: sessions then reset on restart.
app.secret_key = os.environ.get("HELPDESK_SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ROLE_LABELS = {"requester": "Requester", "agent": "Agent", "admin": "Admin"}
STAFF_ROLES = ("agent", "admin")

# Readable labels for the values stored in the database (stored values stay lowercase).
STATUS_LABELS = {"open": "Open", "in_progress": "In Progress", "closed": "Closed"}
PRIORITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}
CATEGORY_LABELS = {"hardware": "Hardware", "software": "Software", "network": "Network",
                   "account": "Account", "other": "Other"}
CATEGORY_HINTS = {
    "hardware": "Computers, printers, monitors and other devices",
    "software": "Applications, installations and program errors",
    "network": "Internet, VPN, Wi-Fi and connectivity problems",
    "account": "Sign-in problems, passwords and access rights",
    "other": "Anything that does not fit the categories above",
}

# SQLite integers are 64-bit; larger IDs from the URL cannot exist.
MAX_DB_ID = 2 ** 63 - 1

# Sidebar items. An item is shown only if its route exists and the user's role
# is allowed, so links for pages that are not built yet never appear.
NAV_ITEMS = [
    {"endpoint": "dashboard", "label": "Dashboard", "icon": "dashboard", "roles": None},
    {"endpoint": "tickets", "label": "Tickets", "icon": "tickets", "roles": None},
    {"endpoint": "create_ticket", "label": "Create Ticket", "icon": "plus", "roles": None},
    {"endpoint": "users", "label": "User Management", "icon": "users", "roles": ("admin",)},
]


# ---------------------------------------------------------------- helpers

def database_available():
    """True if the database file exists. We check first because sqlite3.connect()
    would silently create a new empty file for a missing path."""
    return Path(database.DB_PATH).exists()


def get_csrf_token():
    """One random token per session; every POST form must send it back."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def role_required(*roles):
    """Usage: @role_required("admin") or @role_required("agent", "admin").
    Put it below @login_required."""
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator


@app.context_processor
def inject_template_helpers():
    nav_items = []
    if g.get("user") is not None:
        for item in NAV_ITEMS:
            route_exists = item["endpoint"] in app.view_functions
            role_allowed = item["roles"] is None or g.user["role"] in item["roles"]
            if route_exists and role_allowed:
                nav_items.append(item)
    return {
        "csrf_token": get_csrf_token, "nav_items": nav_items, "role_labels": ROLE_LABELS,
        "status_labels": STATUS_LABELS, "priority_labels": PRIORITY_LABELS,
        "category_labels": CATEGORY_LABELS, "staff_roles": STAFF_ROLES,
    }


# ---------------------------------------------------------------- read-only helpers
# src/users.py has no "list users" function, so these two small queries live here.
# They only read data and never return password hashes.

def get_user_lookup():
    """{user_id: {"username": ..., "role": ...}} used to show names instead of IDs."""
    connection = database.get_connection()
    try:
        rows = connection.execute("SELECT id, username, role FROM users").fetchall()
    finally:
        connection.close()
    return {row["id"]: {"username": row["username"], "role": row["role"]} for row in rows}


def get_agents(active_only=False):
    query = "SELECT id, username, is_active FROM users WHERE role = ?"
    if active_only:
        query += " AND is_active = 1"
    connection = database.get_connection()
    try:
        return connection.execute(query + " ORDER BY username", ("agent",)).fetchall()
    finally:
        connection.close()


def username_for(user_id, users):
    if user_id is None:
        return "System"
    user = users.get(user_id)
    return user["username"] if user else "Unknown user"


def parse_id(value):
    """Turn a form/query value into a safe positive integer ID, or None."""
    value = (value or "").strip()
    if not value.isdecimal() or len(value) > 18:
        return None
    number = int(value)
    return number if 0 < number <= MAX_DB_ID else None


def parse_timestamp(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@app.template_filter("datetime")
def format_datetime(value):
    dt = parse_timestamp(value)
    return dt.strftime("%b %d, %Y %H:%M UTC") if dt else "—"


@app.template_filter("date")
def format_date(value):
    dt = parse_timestamp(value)
    return dt.strftime("%b %d, %Y") if dt else "—"


def format_duration(start, end):
    """Readable time between two timestamps, e.g. '2 h 15 min'."""
    start, end = parse_timestamp(start), parse_timestamp(end)
    if start is None or end is None or end < start:
        return None
    minutes = int((end - start).total_seconds() // 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    days, hours = divmod(hours, 24)
    return f"{days} d {hours} h" if hours else f"{days} d"


def describe_log(log, users):
    """Turn one activity_logs row into a readable sentence for the timeline."""
    action, old, new = log["action"], log["old_value"], log["new_value"]
    if action == "ticket_created":
        text = "created the ticket"
    elif action == "ticket_assigned":
        new_name = username_for(parse_id(new), users)
        if old:
            text = f"reassigned the ticket from {username_for(parse_id(old), users)} to {new_name}"
        else:
            text = f"assigned the ticket to {new_name}"
    elif action == "status_changed":
        text = f"changed the status from {STATUS_LABELS.get(old, old)} to {STATUS_LABELS.get(new, new)}"
    elif action == "priority_changed":
        text = f"changed the priority from {PRIORITY_LABELS.get(old, old)} to {PRIORITY_LABELS.get(new, new)}"
    elif action == "comment_added":
        text = "added a comment"
    else:
        text = "updated the ticket"
    return {"action": action, "actor": username_for(log["user_id"], users),
            "text": text, "created_at": log["created_at"]}


def load_ticket_or_abort(ticket_id):
    """Fetch a ticket the current user may see: 404 if missing, 403 if not allowed.
    Access rules come from the backend function get_ticket_for_user()."""
    if ticket_id > MAX_DB_ID:
        abort(404)
    try:
        ticket = get_ticket_for_user(ticket_id, g.user["id"])
    except PermissionError:
        abort(403)
    if ticket is None:
        abort(404)
    return ticket


def is_staff():
    return g.user is not None and g.user["role"] in STAFF_ROLES


# ---------------------------------------------------------------- request hooks

@app.before_request
def check_database():
    if request.endpoint == "static":
        return None
    if not database_available():
        return render_template("error.html", code=503, title="Database unavailable",
                               message="The application database was not found. "
                                       "Ask an administrator to set it up."), 503
    return None


@app.before_request
def load_current_user():
    """Reload the user from the database on every request, so role changes and
    deactivations take effect immediately, even for users already signed in."""
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    user = get_user_by_id(user_id)
    if user is None or not user["is_active"]:
        session.clear()
        flash("Your session has ended because the account is no longer active.", "danger")
        return
    g.user = user


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent_token = request.form.get("csrf_token", "")
        expected_token = session.get("csrf_token", "")
        if not expected_token or not secrets.compare_digest(sent_token, expected_token):
            abort(400, description="Your form has expired. Please reload the page and try again.")


# ---------------------------------------------------------------- routes

@app.route("/")
def index():
    if g.user is not None:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("dashboard"))

    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = authenticate_user(username, password)
        if user is None:
            existing = get_user_by_username(username) if username else None
            if existing is not None and not existing["is_active"] and password:
                flash("This account has been deactivated. Please contact an administrator.", "danger")
            else:
                flash("Invalid username or password.", "danger")
            return render_template("login.html", username=username), 401

        # Start a fresh session so nothing from before the login is kept.
        session.clear()
        session["user_id"] = user["id"]
        flash("You are signed in.", "success")  # the dashboard header already greets the user
        return redirect(url_for("dashboard"))

    return render_template("login.html", username=username)


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("dashboard"))

    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", username=username), 400

        try:
            # Public sign-ups are always requesters; any "role" field sent is ignored.
            create_user(username, password, "requester")
        except ValueError as error:
            flash(str(error), "danger")
            return render_template("register.html", username=username), 400

        flash("Account created. You can now sign in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", username=username)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    # All filtering and calculations happen in src/dashboard.py (read-only).
    data = get_dashboard_data(g.user["id"], g.user["role"])
    return render_template("dashboard.html", active_page="dashboard", data=data)


# ---------------------------------------------------------------- tickets

def search_text(value):
    """Lowercase text for case-insensitive search in English and Turkish.

    All forms of the letter i (I, İ, i, ı) are treated as the same letter, so
    "yazıcı" finds "YAZICI" and "printer" still finds "PRINTER".
    """
    text = str(value or "")
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


def get_filtered_tickets():
    """Read the ticket filters from the URL and return (filters, ticket_rows).
    Shared by the ticket list and the CSV export so both always match."""
    # Read filters from the URL (?q=...&status=...) so they survive a page refresh.
    filters = {
        "q": request.args.get("q", "").strip()[:100],
        "status": request.args.get("status", ""),
        "priority": request.args.get("priority", ""),
        "category": request.args.get("category", ""),
        "assigned": request.args.get("assigned", ""),
    }
    # Unknown values are ignored instead of causing an error.
    if filters["status"] not in VALID_STATUSES:
        filters["status"] = ""
    if filters["priority"] not in VALID_PRIORITIES:
        filters["priority"] = ""
    if filters["category"] not in VALID_CATEGORIES:
        filters["category"] = ""

    # Requesters ALWAYS get only their own tickets, whatever the URL says.
    created_by = None if is_staff() else g.user["id"]

    assigned_to = None
    only_unassigned = False
    if is_staff() and filters["assigned"] == "unassigned":
        only_unassigned = True
    elif is_staff() and parse_id(filters["assigned"]) is not None:
        assigned_to = parse_id(filters["assigned"])
    else:
        filters["assigned"] = ""

    ticket_rows = get_all_tickets(
        status=filters["status"] or None,
        priority=filters["priority"] or None,
        category=filters["category"] or None,
        created_by=created_by,
        assigned_to=assigned_to,
    )
    if only_unassigned:
        ticket_rows = [row for row in ticket_rows if row["assigned_to"] is None]
    if filters["q"]:
        # Searched here instead of with SQL LIKE, which ignores case only for
        # English letters ("şifre" would not find "Şifre").
        query = search_text(filters["q"])
        ticket_rows = [row for row in ticket_rows
                       if query in search_text(row["title"]) or query in search_text(row["description"])]
    return filters, ticket_rows


@app.route("/tickets")
@login_required
def tickets():
    filters, ticket_rows = get_filtered_tickets()
    # Only the filters that are set are passed on to the export link.
    active_filters = {key: value for key, value in filters.items() if value}
    return render_template(
        "tickets.html", active_page="tickets", tickets=ticket_rows, filters=filters,
        has_filters=bool(active_filters), active_filters=active_filters, users=get_user_lookup(),
        agents=get_agents() if is_staff() else [],
        statuses=VALID_STATUSES, priorities=VALID_PRIORITIES, categories=VALID_CATEGORIES,
    )


# Columns of the exported CSV file. Password hashes or other user fields are never included.
EXPORT_FIELDS = ["id", "title", "description", "category", "priority", "status",
                 "created_by", "assigned_to", "created_at", "updated_at",
                 "first_response_at", "closed_at"]


def csv_safe(value):
    """Stop spreadsheet programs from running a cell as a formula
    (e.g. a title like '=HYPERLINK(...)'). Only the exported copy is changed."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


@app.route("/tickets/export")
@login_required
@role_required(*STAFF_ROLES)
def export_tickets():
    _, ticket_rows = get_filtered_tickets()   # same filters as the ticket list
    user_lookup = get_user_lookup()

    export_rows = []
    for ticket in ticket_rows:
        row = {field: ticket[field] for field in EXPORT_FIELDS}
        # Show usernames instead of user IDs.
        row["created_by"] = username_for(ticket["created_by"], user_lookup)
        row["assigned_to"] = username_for(ticket["assigned_to"], user_lookup) if ticket["assigned_to"] else ""
        export_rows.append({key: csv_safe(value) for key, value in row.items()})

    # The CSV is built in memory with the existing export module; no file is written.
    # The BOM (﻿) lets Excel recognise the text as UTF-8.
    csv_text = "﻿" + tickets_to_csv_string(export_rows, fields=EXPORT_FIELDS)
    filename = f"helpdesk_tickets_{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.csv"
    # Flask adds "; charset=utf-8" to text mimetypes itself, so it is not repeated here.
    return Response(csv_text, mimetype="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    })


@app.route("/tickets/new", methods=["GET", "POST"], endpoint="create_ticket")
@login_required
def new_ticket():
    form = {"title": "", "description": "", "category": ""}
    errors = {}

    if request.method == "POST":
        form = {
            "title": request.form.get("title", "").strip(),
            "description": request.form.get("description", "").strip(),
            "category": request.form.get("category", ""),
        }
        if not form["title"]:
            errors["title"] = "Please enter a title."
        if not form["description"]:
            errors["description"] = "Please describe the problem."
        if form["category"] not in VALID_CATEGORIES:
            errors["category"] = "Please choose a category."

        if not errors:
            try:
                # created_by comes from the session, never from the form.
                # priority is left out so the backend calculates it automatically.
                ticket_id = create_ticket(
                    created_by=g.user["id"], title=form["title"],
                    description=form["description"], category=form["category"],
                )
            except ValueError:
                flash("The ticket could not be created. Please check the form and try again.", "danger")
            else:
                flash(f"Ticket #{ticket_id} has been created.", "success")
                # Post/Redirect/Get: refreshing the next page will not resubmit the form.
                return redirect(url_for("ticket_detail", ticket_id=ticket_id))

        return render_template("create_ticket.html", active_page="create_ticket", form=form,
                               errors=errors, categories=VALID_CATEGORIES,
                               category_hints=CATEGORY_HINTS), 400

    return render_template("create_ticket.html", active_page="create_ticket", form=form,
                           errors=errors, categories=VALID_CATEGORIES, category_hints=CATEGORY_HINTS)


@app.route("/tickets/<int:ticket_id>")
@login_required
def ticket_detail(ticket_id):
    ticket = load_ticket_or_abort(ticket_id)
    users = get_user_lookup()
    comments = get_comments_for_user(ticket_id, g.user["id"])
    logs = [describe_log(log, users) for log in get_logs_for_user(ticket_id, g.user["id"])]

    # Valid next statuses come straight from the backend's ALLOWED_TRANSITIONS.
    next_statuses = [s for s in VALID_STATUSES if s in ALLOWED_TRANSITIONS.get(ticket["status"], set())]
    # Backend rule: staff, or the requester who created the ticket, may change status.
    can_change_status = is_staff() or ticket["created_by"] == g.user["id"]

    return render_template(
        "ticket_detail.html", active_page="tickets", ticket=ticket, users=users,
        comments=comments, logs=logs, next_statuses=next_statuses,
        can_change_status=can_change_status,
        agents=get_agents(active_only=True) if is_staff() else [],
        priorities=VALID_PRIORITIES,
        first_response_time=format_duration(ticket["created_at"], ticket["first_response_at"]),
        resolution_time=format_duration(ticket["created_at"], ticket["closed_at"]),
    )


@app.route("/tickets/<int:ticket_id>/comments", methods=["POST"])
@login_required
def ticket_comment(ticket_id):
    ticket = load_ticket_or_abort(ticket_id)  # requesters: only their own tickets
    content = request.form.get("content", "").strip()

    if not content:
        flash("Comment cannot be empty.", "danger")
    elif ticket["status"] == "closed":
        flash("Closed tickets do not accept new comments. Reopen the ticket first.", "danger")
    else:
        try:
            # add_comment also updates first_response_at and writes the activity log.
            add_comment(ticket_id, g.user["id"], content)
        except PermissionError:
            abort(403)
        except ValueError:
            flash("Your comment could not be added.", "danger")
        else:
            flash("Comment added.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id) + "#conversation")


@app.route("/tickets/<int:ticket_id>/assign", methods=["POST"])
@login_required
@role_required(*STAFF_ROLES)
def ticket_assign(ticket_id):
    load_ticket_or_abort(ticket_id)
    agent_id = parse_id(request.form.get("agent_id"))

    if agent_id is None:
        flash("Please choose an agent.", "danger")
    else:
        try:
            # assign_ticket rejects inactive, missing and non-agent users.
            assign_ticket(ticket_id, g.user["id"], agent_id)
        except PermissionError:
            abort(403)
        except ValueError:
            flash("Tickets can only be assigned to an active agent.", "danger")
        else:
            flash(f"Ticket assigned to {username_for(agent_id, get_user_lookup())}.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/status", methods=["POST"])
@login_required
def ticket_status(ticket_id):
    ticket = load_ticket_or_abort(ticket_id)
    new_status = request.form.get("status", "")

    if not new_status:
        flash("Please choose a status.", "danger")
    elif new_status not in ALLOWED_TRANSITIONS.get(ticket["status"], set()):
        flash("This status change is not allowed.", "danger")
    else:
        try:
            update_ticket_status(ticket_id, g.user["id"], new_status)
        except PermissionError:
            abort(403)
        except ValueError:
            flash("The status could not be changed.", "danger")
        else:
            if new_status == "closed":
                flash("Ticket closed.", "success")
            elif ticket["status"] == "closed":
                flash("Ticket reopened.", "success")
            else:
                flash(f"Status changed to {STATUS_LABELS[new_status]}.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


@app.route("/tickets/<int:ticket_id>/priority", methods=["POST"])
@login_required
@role_required(*STAFF_ROLES)
def ticket_priority(ticket_id):
    ticket = load_ticket_or_abort(ticket_id)
    new_priority = request.form.get("priority", "")

    if new_priority not in VALID_PRIORITIES:
        flash("Please choose a valid priority.", "danger")
    elif new_priority == ticket["priority"]:
        flash("The priority is unchanged.", "info")
    else:
        try:
            update_ticket_priority(ticket_id, g.user["id"], new_priority)
        except PermissionError:
            abort(403)
        except ValueError:
            flash("The priority could not be changed.", "danger")
        else:
            flash(f"Priority changed to {PRIORITY_LABELS[new_priority]}.", "success")
    return redirect(url_for("ticket_detail", ticket_id=ticket_id))


# ---------------------------------------------------------------- user management (admin only)

def get_users(search="", role="", status=""):
    """Read-only user list for the admin page. password_hash is never selected."""
    query = "SELECT id, username, role, is_active, created_at FROM users WHERE 1=1"
    params = []
    if search:
        query += " AND username LIKE ?"
        params.append(f"%{search}%")
    if role:
        query += " AND role = ?"
        params.append(role)
    if status == "active":
        query += " AND is_active = 1"
    elif status == "inactive":
        query += " AND is_active = 0"
    connection = database.get_connection()
    try:
        return connection.execute(query + " ORDER BY username", params).fetchall()
    finally:
        connection.close()


def count_active_admins():
    connection = database.get_connection()
    try:
        return connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = ? AND is_active = 1", ("admin",)
        ).fetchone()[0]
    finally:
        connection.close()


@app.route("/users")
@login_required
@role_required("admin")
def users():
    filters = {
        "q": request.args.get("q", "").strip()[:50],
        "role": request.args.get("role", ""),
        "status": request.args.get("status", ""),
    }
    if filters["role"] not in ROLE_LABELS:
        filters["role"] = ""
    if filters["status"] not in ("active", "inactive"):
        filters["status"] = ""
    user_rows = get_users(filters["q"], filters["role"], filters["status"])
    return render_template("users.html", active_page="users", user_rows=user_rows,
                           filters=filters, has_filters=any(filters.values()))


@app.route("/users/new", methods=["GET", "POST"], endpoint="create_user_page")
@login_required
@role_required("admin")
def new_user():
    form = {"username": "", "role": "requester"}
    errors = {}

    if request.method == "POST":
        # Passwords are only read here; they are never put back into the form or logged.
        form = {"username": request.form.get("username", "").strip(),
                "role": request.form.get("role", "")}
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not form["username"]:
            errors["username"] = "Please enter a username."
        if form["role"] not in ROLE_LABELS:
            errors["role"] = "Please choose a valid role."
        if password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            try:
                create_user(form["username"], password, form["role"])
            except ValueError as error:
                # Backend messages (users.py) are English, e.g. "Username already exists."
                errors["form"] = str(error)
            else:
                flash(f"User {form['username']} has been created.", "success")
                return redirect(url_for("users"))

        return render_template("create_user.html", active_page="users", form=form,
                               errors=errors), 400

    return render_template("create_user.html", active_page="users", form=form, errors=errors)


@app.route("/users/<int:user_id>/deactivate", methods=["POST"])
@login_required
@role_required("admin")
def deactivate_user_page(user_id):
    target = get_user_by_id(user_id) if user_id <= MAX_DB_ID else None
    if target is None:
        abort(404)

    if request.form.get("confirm") != "yes":
        flash("Please confirm the deactivation.", "danger")
    elif target["id"] == g.user["id"]:
        flash("You cannot deactivate your own account.", "danger")
    elif not target["is_active"]:
        flash(f"{target['username']} is already inactive.", "info")
    elif target["role"] == "admin" and count_active_admins() <= 1:
        flash("The last active administrator cannot be deactivated.", "danger")
    elif deactivate_user(user_id):
        # Tickets, comments and activity stay as they are; nothing is deleted or reassigned.
        flash(f"{target['username']} has been deactivated.", "success")
    else:
        flash("The account could not be deactivated.", "danger")
    return redirect(url_for("users"))


# ---------------------------------------------------------------- error pages

@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, title="Bad request",
                           message=error.description), 400


@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, title="Access denied",
                           message="You do not have permission to view this page."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, title="Page not found",
                           message="The page you are looking for does not exist."), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return render_template("error.html", code=405, title="Method not allowed",
                           message="This action is not allowed for this address."), 405


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500, title="Something went wrong",
                           message="An unexpected error occurred. Please try again."), 500


if __name__ == "__main__":
    if not database_available():
        print(f"Warning: database not found at {database.DB_PATH}. "
              "Set HELPDESK_DB_PATH to an existing database file.")
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
