# SE307 - Help-Desk Ticket System

## 1. Project Overview

The Help-Desk Ticket System is a web application developed using Python, Flask, and SQLite.

The system allows users to create support tickets and allows support staff to manage, assign, comment on, and close these tickets.

## 2. Technologies

- **Python (3.11+):** Main programming language.
- **Flask:** Web application framework (`Flask==3.1.3`, the only dependency in `requirements.txt`).
- **Jinja2:** Server-side HTML templates (installed with Flask).
- **Werkzeug:** Password hashing (installed with Flask).
- **SQLite:** Database management through Python's built-in `sqlite3` module.
- **HTML:** Web page structure.
- **CSS:** Web page styling and responsive layout.
- **SVG:** Icons and dashboard charts, drawn inline without external libraries.
- **unittest:** Automated testing.
- **GitHub:** Version control and team collaboration.

## 3. System Architecture

The application consists of four layers. Each layer only talks to the layer below it.

```mermaid
flowchart TB
    Browser["Browser"]
    subgraph Presentation["Presentation layer"]
        Templates["templates/*.html<br/>Jinja2 pages"]
        CSS["static/style.css"]
    end
    subgraph Application["Application layer"]
        App["app.py<br/>routes, sessions, CSRF,<br/>role checks, form validation"]
    end
    subgraph Backend["Backend modules (src/)"]
        Users["users.py"]
        Tickets["tickets.py"]
        Comments["comments.py"]
        Logs["activity_log.py"]
        Priority["priority.py"]
        Stats["statistics.py"]
        Export["export.py"]
        Dash["dashboard.py"]
    end
    subgraph Data["Data layer"]
        DBpy["database.py"]
        DB[("SQLite<br/>data/helpdesk.db")]
    end

    Browser -- "HTTP requests" --> App
    App -- "render" --> Templates
    Templates --> Browser
    App --> Users & Tickets & Comments & Logs & Export & Dash
    Tickets --> Priority
    Tickets & Comments --> Logs
    Dash --> Stats
    Users & Tickets & Comments & Logs & Dash --> DBpy
    DBpy --> DB
```

### Frontend

The frontend contains Jinja2 HTML templates and one CSS file. Pages are rendered on the server, so no JavaScript framework is required. The layout adapts to desktop, tablet and mobile screens.

| Template | Purpose |
|---|---|
| `base.html` | Layout for signed-in pages (sidebar, header, notifications) |
| `auth_base.html` | Layout for the sign-in and registration pages |
| `_icons.html`, `_flashes.html` | Shared icon, badge and notification snippets |
| `index.html`, `login.html`, `register.html` | Public pages |
| `dashboard.html` | Dashboard and charts |
| `tickets.html`, `create_ticket.html`, `ticket_detail.html` | Ticket pages |
| `users.html`, `create_user.html` | Administrator user management |
| `error.html` | Error pages (400, 403, 404, 405, 500, 503) |

### Application layer

`app.py` receives every request. It:

- checks the session and CSRF token;
- decides whether the user's role may use the page;
- validates form input;
- calls the backend modules;
- renders a template or redirects.

It does not reimplement the business rules: ticket permissions, status transitions, comment rules and priority rules stay in the backend modules.

### Backend

The backend modules in `src/` contain the business rules and database operations.

### Database

SQLite stores users, tickets, comments, and activity logs. `database.py` opens connections with foreign keys enabled and creates the tables when `seed_data.py` initializes a new database. The web application never creates or fills the database itself.

## 4. Main Modules

| File | Responsibility |
|---|---|
| `app.py` | Starts the Flask application and handles web routes, sessions and authorization. |
| `database.py` | Manages SQLite database connections and the schema. |
| `seed_data.py` | Creates the synthetic demo data for a new local database. |
| `src/users.py` | Manages users and roles. |
| `src/tickets.py` | Manages support tickets and their statuses. |
| `src/comments.py` | Manages ticket comments. |
| `src/activity_log.py` | Records ticket activities. |
| `src/priority.py` | Implements automatic priority rules. |
| `src/statistics.py` | Calculates response-time statistics. |
| `src/export.py` | Exports ticket data to CSV. |
| `src/dashboard.py` | Prepares dashboard statistics. |

## 5. Flask Routes

| Route | Method | Access | Purpose |
|---|---|---|---|
| `/` | GET | Everyone | Landing page (signed-in users go to the dashboard) |
| `/login` | GET, POST | Everyone | Sign in |
| `/register` | GET, POST | Everyone | Create a requester account |
| `/logout` | POST | Signed in | Sign out |
| `/dashboard` | GET | Signed in | Role-based dashboard |
| `/tickets` | GET | Signed in | Ticket list with search and filters |
| `/tickets/new` | GET, POST | Signed in | Create a ticket |
| `/tickets/<id>` | GET | Owner or staff | Ticket detail, conversation and activity |
| `/tickets/<id>/comments` | POST | Owner or staff | Add a comment |
| `/tickets/<id>/status` | POST | Owner or staff | Change the status |
| `/tickets/<id>/assign` | POST | Agent, admin | Assign to an active agent |
| `/tickets/<id>/priority` | POST | Agent, admin | Change the priority |
| `/tickets/export` | GET | Agent, admin | Download the filtered list as CSV |
| `/users` | GET | Admin | User list with filters |
| `/users/new` | GET, POST | Admin | Create a user with any role |
| `/users/<id>/deactivate` | POST | Admin | Deactivate an account |

"Owner" means the requester who created the ticket. "Staff" means agents and admins.

## 6. Authentication and Session Flow

```mermaid
sequenceDiagram
    actor User
    participant App as app.py
    participant Users as src/users.py
    participant DB as SQLite

    User->>App: GET /login
    App-->>User: Form with CSRF token
    User->>App: POST /login (username, password, token)
    App->>App: Check CSRF token
    App->>Users: authenticate_user()
    Users->>DB: Find active user, verify password hash
    Users-->>App: User or None
    alt Valid credentials
        App->>App: Clear old session, store user ID
        App-->>User: Redirect to /dashboard
    else Invalid credentials
        App-->>User: Error message (HTTP 401)
    end
    Note over App,DB: On every later request the user is reloaded from the database. Inactive accounts are signed out immediately.
```

Security measures:

- Passwords are hashed by `src/users.py`. Password hashes are never sent to templates or exports.
- Every POST form carries a per-session CSRF token, compared in constant time.
- The session is cleared on sign-in and sign-out.
- The session secret comes from the `HELPDESK_SECRET_KEY` environment variable, or a random key is generated on start.
- Debug mode is only enabled when `FLASK_DEBUG=1`.
- `login_required` and `role_required(...)` decorators protect the routes.
- SQL statements use parameters, never string formatting.

## 7. Role-Based Filtering

Data is filtered on the server before it reaches a template:

- **Requesters** only receive their own tickets, comments and activity. The ticket list forces the creator filter to the signed-in user, whatever the URL contains. Opening another user's ticket returns HTTP 403.
- **Agents and admins** receive all tickets and may use the assignment filter, including "Unassigned".
- **Only admins** can open the user management pages.
- The backend modules repeat the permission checks (`PermissionError`), so the web layer and the business rules both protect the data.

## 8. Dashboard Data Processing

```mermaid
flowchart LR
    A["get_visible_tickets(user)<br/>get_visible_logs(user)"] --> B["calculate_ticket_statistics()<br/>src/statistics.py"]
    B --> C["src/dashboard.py<br/>summary, percentages,<br/>chart segments, recent items"]
    C --> D["dashboard.html<br/>cards, SVG donut, bars"]
```

1. `src/dashboard.py` first loads only the tickets and activity logs the user may see.
2. `src/statistics.py` calculates counts and the average first-response and resolution times.
3. `src/dashboard.py` turns the results into percentages, chart segments and short lists. These are the five newest tickets and activities, the agent's own assignments, unassigned open tickets, and, for admins, an operations breakdown.
4. `dashboard.html` draws the donut chart as SVG circles and the priority chart with CSS bars.

The dashboard only reads data.

## 9. CSV Export Workflow

```mermaid
flowchart LR
    A["Export CSV button<br/>(current filters in URL)"] --> B["/tickets/export<br/>staff only"]
    B --> C["get_filtered_tickets()<br/>same as ticket list"]
    C --> D["Replace user IDs<br/>with usernames"]
    D --> E["csv_safe()<br/>formula protection"]
    E --> F["tickets_to_csv_string()<br/>src/export.py"]
    F --> G["UTF-8 BOM + download<br/>helpdesk_tickets_YYYY-MM-DD.csv"]
```

The CSV file is built in memory and sent with `Cache-Control: no-store`; nothing is written to disk.

## 10. Database Design

The database contains four main tables:

- **users:** Stores user information and roles.
- **tickets:** Stores support requests, priorities, statuses, assignments, and timestamps.
- **comments:** Stores comments related to tickets.
- **activity_logs:** Stores the history of ticket operations.

Details: [Database Design](database_design.md)

## 11. Ticket Workflow

1. A user creates a support ticket.
2. The ticket receives an initial status of Open.
3. The system determines the ticket priority using predefined rules.
4. Support staff assigns the ticket to a staff member.
5. The assigned staff member works on the ticket and adds comments. The first staff comment records the first response time.
6. The ticket status changes to In Progress.
7. After resolving the problem, the ticket is marked as Closed. A closed ticket can be reopened.
8. Important actions are recorded in the activity log.

Allowed status transitions (defined in `src/tickets.py`):

```mermaid
stateDiagram-v2
    [*] --> open
    open --> in_progress
    open --> closed
    in_progress --> open
    in_progress --> closed
    closed --> open
```

## 12. Features

### Core Features
- User roles and permissions
- Ticket creation and management
- Ticket assignment
- Status workflow
- Search and filtering
- Activity logs

### Required Extensions
- Response-time statistics
- Automatic priority rules
- CSV export

### Additional Feature
- Dashboard with ticket statistics and charts: **implemented — pending instructor approval.**

The additional feature requires written agreement with the instructor.

## 13. Team Collaboration

Each team member develops their assigned module in a separate Git branch.

All changes are reviewed and integrated into the main branch through pull requests.

## 14. Project Status

All planned modules and features are implemented and integrated into the Flask application. They are covered by 273 automated tests that use temporary databases. The dashboard is the only part still awaiting the instructor's approval as the additional feature.
