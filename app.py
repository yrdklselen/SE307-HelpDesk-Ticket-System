"""HelpDesk - Flask web application (SE307).

Run with:  python app.py

Environment variables (all optional):
    HELPDESK_SECRET_KEY  secret used to sign the session cookie
    HELPDESK_DB_PATH     path to the SQLite database file to use
    FLASK_DEBUG          set to "1" to enable debug mode (off by default)
"""
import os
import secrets
from functools import wraps
from pathlib import Path

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for,
)

import database
from src.users import authenticate_user, create_user, get_user_by_id, get_user_by_username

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
    return {"csrf_token": get_csrf_token, "nav_items": nav_items, "role_labels": ROLE_LABELS}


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
        flash(f"Welcome back, {user['username']}.", "success")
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
    return render_template("dashboard.html", active_page="dashboard")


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
