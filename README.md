# SE307-28 Help-Desk Ticket System

**Course:** SE307 Programming with Python · Fall 2026–27  
**Topic code:** SE307-28  
**Working as:** Group (4 members)  
**Agreed extra feature(s):** Dashboard and ticket overview (implemented — pending instructor approval)

## Members

| Name | Student no. | GitHub username |
|---|---|---|
| Selenur Yurdakul | 230201066 | @yrdklselen |
| Yağmur Doğan | 230201054 | @Yağmur-Doğan |
| Nisa Bahar Ciğer | 230201076 | @nisabaharciger |
| Hasan Furkan Hendan | 230201031 | @Furkanhendan |

## What the project does

The Help-Desk Ticket System is a web application for reporting and managing technical support requests. Requesters open tickets and follow them through to resolution. Support agents and administrators assign, prioritize, discuss and close them.

The application is built with Python, Flask and SQLite and runs locally in the browser.

## Implemented features

| Feature | Status |
|---|---|
| User registration and sign-in | Implemented |
| Session management and CSRF protection | Implemented |
| Role-based access control (requester, agent, admin) | Implemented |
| Ticket creation and management | Implemented |
| Ticket assignment to active agents | Implemented |
| Status workflow (open, in progress, closed, reopen) | Implemented |
| Ticket searching and filtering | Implemented |
| Comments and activity history | Implemented |
| Response-time statistics | Implemented |
| Automatic ticket priority rules | Implemented |
| CSV export | Implemented |
| User management for administrators | Implemented |
| Responsive interface (desktop, tablet, mobile) | Implemented |
| Automated tests | Implemented |
| Dashboard and ticket overview (additional feature) | Implemented — pending instructor approval |

## Technologies

| Technology | Purpose |
|---|---|
| Python 3.11+ | Application and backend logic |
| Flask 3.1.3 | Web application framework (the only entry in `requirements.txt`) |
| Jinja2 | HTML templates (installed with Flask) |
| Werkzeug | Secure password hashing (installed with Flask) |
| SQLite (`sqlite3` standard library) | Relational database |
| HTML, CSS and inline SVG | User interface and charts (no JavaScript framework, no chart library) |
| unittest | Automated testing |
| Git and GitHub | Version control and collaboration |

## System architecture

The application has three layers:

```mermaid
flowchart LR
    Browser["Browser"] --> Flask["app.py<br/>Flask routes, sessions,<br/>authorization"]
    Flask --> Templates["templates/ + static/<br/>Jinja2 pages and CSS"]
    Flask --> Backend["src/<br/>business logic modules"]
    Backend --> DB[("SQLite<br/>data/helpdesk.db")]
```

- **Application layer (`app.py`):** routes, sign-in and sessions, CSRF checks, role checks and form validation. It calls the backend modules and never writes SQL for ticket business rules itself.
- **Presentation layer (`templates/`, `static/style.css`):** server-rendered Jinja2 pages.
- **Backend modules (`src/`):** users, tickets, comments, activity logs, priority rules, statistics, CSV export and dashboard data.
- **Data layer (`database.py`):** SQLite connections and the database schema.

Detailed architecture documentation: [Architecture](docs/architecture.md)

## How to install and run

### Option A — Google Colab

This project is a Flask web application and is intended to run locally. A Google Colab notebook is not included.

### Option B — On your computer

**Requirements:** Python **3.11 or newer** and Git. The installation was verified on **Windows with Python 3.13.14**. The macOS/Linux commands below follow the standard Python conventions but have not been tested by the team.

**1. Clone the repository**

```bash
git clone https://github.com/yrdklselen/SE307-HelpDesk-Ticket-System.git
```

**2. Open the project folder**

```bash
cd SE307-HelpDesk-Ticket-System
```

**3. Create a virtual environment**

A virtual environment keeps the project's libraries separate from other Python projects on your computer.

Windows PowerShell:

```powershell
python -m venv .venv
```

macOS / Linux:

```bash
python3 -m venv .venv
```

**4. Activate the virtual environment**

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the same window and try again.

**5. Install the required libraries**

```bash
pip install -r requirements.txt
```

**6. Create the demo database (fresh installation only)**

```bash
python seed_data.py
```

This creates `data/helpdesk.db` with the tables and the synthetic demo data. On a fresh database it creates 6 users, 10 tickets, 8 comments and 34 activity records. Running it again does not create duplicates.

The web application never creates or fills the database on its own. If the database file is missing, every page shows a "Database unavailable" message (HTTP 503) until step 6 has been run.

**7. Start the application**

```bash
python app.py
```

**8. Open the application**

Open <http://127.0.0.1:5000> in your browser and sign in with one of the [demo accounts](#demo-accounts). Stop the server with `Ctrl+C`.

### Optional environment variables

None of these are required for a local demonstration.

| Variable | Effect | Default |
|---|---|---|
| `HELPDESK_DB_PATH` | Path to an existing SQLite database for `app.py` to use instead of `data/helpdesk.db`. The file must already exist; `seed_data.py` always writes to `data/helpdesk.db`. | `data/helpdesk.db` |
| `HELPDESK_SECRET_KEY` | Secret key used to sign session cookies. Set it to keep users signed in across server restarts. | A new random key on every start |
| `FLASK_DEBUG` | Set to `1` to enable Flask debug mode during development. Never enable it on a shared machine. | Off |

Example (Windows PowerShell):

```powershell
$env:HELPDESK_SECRET_KEY = "replace-with-your-own-random-value"
python app.py
```

Example (macOS / Linux):

```bash
HELPDESK_SECRET_KEY="replace-with-your-own-random-value" python3 app.py
```

## Demo accounts

These accounts are created by `seed_data.py`. They are **synthetic credentials for local educational demonstrations only**. They do not belong to real people and must not be used in a production environment.

| Username | Demo password | Role |
|---|---|---|
| `demo_admin` | `DemoAdmin123!` | Admin |
| `demo_agent1` | `DemoAgent123!` | Agent |
| `demo_agent2` | `DemoAgent123!` | Agent |
| `demo_requester1` | `DemoUser123!` | Requester |
| `demo_requester2` | `DemoUser123!` | Requester |
| `demo_requester3` | `DemoUser123!` | Requester |

New accounts created through the registration page are always requesters. Agents and admins can only be created by an administrator.

## User roles and permissions

| Action | Requester | Agent | Admin |
|---|:---:|:---:|:---:|
| Register and sign in | Yes | Yes | Yes |
| Create tickets | Yes | Yes | Yes |
| View tickets | Own only | All | All |
| Comment on open tickets | Own only | All | All |
| Change ticket status | Own only | All | All |
| Assign tickets to agents | No | Yes | Yes |
| Change ticket priority | No | Yes | Yes |
| Export tickets to CSV | No | Yes | Yes |
| View the dashboard | Own tickets | All tickets | All tickets and operations |
| Create users and deactivate accounts | No | No | Yes |

Permissions are checked on the server for every request, not only hidden in the interface. A requester who opens another user's ticket URL receives "403 Forbidden". The signed-in user is reloaded from the database on every request, so a deactivated account is signed out immediately.

Administrators cannot deactivate their own account or the last active administrator. Deactivation never deletes tickets, comments or activity history.

## Ticket workflow

```mermaid
stateDiagram-v2
    [*] --> open: ticket created
    open --> in_progress
    open --> closed
    in_progress --> open
    in_progress --> closed
    closed --> open: reopen
```

1. A user creates a ticket with a title, description and category. Its status is **Open**.
2. The priority is calculated automatically from the title, description and category (`src/priority.py`):
   - **Critical:** the keywords "down", "outage", "data loss", "security", "breach", "çöktü", "güvenlik" or "veri kaybı".
   - **High:** the keywords "urgent", "error", "failed", "blocked", "acil", "hata" or "çalışmıyor".
   - **Low:** otherwise.

   Keywords are matched as whole words and regardless of capitalization, including Turkish capitals (for example "ACİL" or "VERİ KAYBI"). Punctuation around a keyword is fine ("Server is down."), but a keyword inside a longer word is ignored: "download" does not count as "down", and "Hatay" does not count as "hata". If both levels match, Critical wins. Inflected Turkish forms such as "hatası" are not recognized, because only the exact keywords are listed.
3. Staff assign the ticket to an active agent and can change the priority manually. The agent menu has no preselected agent for an unassigned ticket, so an agent must be chosen explicitly.
4. Comments are exchanged on the ticket page. The first staff reply records the first response time.
5. The status moves through the allowed transitions shown above. The status menu has no preselected value, so a status must be chosen explicitly.
6. Closed tickets do not accept comments until they are reopened.
7. Every creation, assignment, status change, priority change and comment is recorded in the ticket's activity history.

## Dashboard and analytics

*Additional feature — implemented, pending instructor approval.*

The dashboard (`/dashboard`, data prepared by `src/dashboard.py`) shows statistics calculated only from the tickets the signed-in user is allowed to see:

- Summary cards: total, open, in-progress and closed tickets.
- Status distribution as an SVG donut chart.
- Priority distribution as a bar chart.
- Average first-response time and average resolution time (from `src/statistics.py`).
- The five most recent tickets and the five most recent activities.
- **Agents:** tickets assigned to them, plus the number of unassigned open tickets.
- **Admins:** the number of unassigned open tickets and a breakdown of all recorded operations.

The dashboard only reads data; it never changes tickets.

## CSV export

Agents and administrators can download the ticket list with the **Export CSV** button on the Tickets page (`/tickets/export`).

- The export uses the same search and filters as the list currently on screen.
- Columns: id, title, description, category, priority, status, created by, assigned to, and the created, updated, first response and closed timestamps.
- User IDs are replaced with usernames, and password data is never exported.
- The file is UTF-8 with a byte order mark, so Excel shows Turkish characters correctly.
- Values starting with `=`, `+`, `-`, `@`, a tab or a carriage return are prefixed with `'` to prevent spreadsheet formula injection.
- The file name is `helpdesk_tickets_YYYY-MM-DD.csv`. The file is generated in memory; nothing is saved on the server.

## Database

The project uses SQLite to store application data.

The database consists of four main tables:

| Table | Purpose |
|---|---|
| users | User accounts, roles, and account status |
| tickets | Technical support requests |
| comments | Communication between users and support staff |
| activity_logs | Ticket operation history |

The database and backend modules include:

- Primary and foreign key constraints
- Unique usernames
- Secure password hashing
- Input validation
- Account deactivation
- Parameterized SQL queries
- UTC timestamps
- Transaction management and rollback
- Ticket assignment validation
- First response timestamp tracking
- Ticket activity logging

Stored values are lowercase (for example `open`, `in_progress`, `closed`, `requester`). The interface shows readable English labels without changing the stored data.

### Database Relationships

- A user can create multiple tickets.
- An agent can be assigned multiple tickets.
- A ticket can contain multiple comments.
- A user can create multiple comments.
- A ticket can contain multiple activity logs.
- A user can be associated with multiple activity logs.

Detailed database documentation:

[Database Design](docs/database_design.md)

## Demo Data

The project uses synthetic data for development and testing. `python seed_data.py` creates the demo users listed in [Demo accounts](#demo-accounts), together with tickets, comments and activity records.

### Demo User Distribution

| Role | Number of Users |
|---|---:|
| Admin | 1 |
| Agent | 2 |
| Requester | 3 |
| Total | 6 |

On a fresh database, the script creates 6 users, 10 tickets, 8 comments, and 34 activity records. The ticket distribution is 4 open, 3 in_progress, and 3 closed. The script can be executed repeatedly without duplicating demo users or tickets.

Some demo ticket titles and descriptions are written in Turkish. They are stored data and are displayed as entered.

The generated SQLite database is excluded from version control.

## Automated Testing

The project uses Python's built-in `unittest` framework. No additional test libraries are required.

Every test creates its own **temporary SQLite database** and removes it afterwards. The tests never read or modify `data/helpdesk.db`.

### Run all tests

```bash
python -m unittest discover -s tests -v
```

### Run a single test file

```bash
python -m unittest discover -s tests -p "test_ticket_routes.py" -v
```

### Verified Test Results

| Test File | What it covers | Tests | Passed | Failed |
|---|---|---:|---:|---:|
| test_database.py | Tables, keys and constraints | 6 | 6 | 0 |
| test_users.py | Registration, validation, password hashing, authentication, deactivation | 19 | 19 | 0 |
| test_integration.py | Backend module interaction and transaction rollback | 14 | 14 | 0 |
| test_statistics_automation.py | Statistics, priority rules and CSV generation | 4 | 4 | 0 |
| test_backend_regression.py | Activity logging, statistics and export compatibility, demo data | 7 | 7 | 0 |
| test_flask.py | Pages, sign-in, registration, sessions, CSRF and error pages | 24 | 24 | 0 |
| test_ticket_routes.py | Ticket list, filters, creation, detail, comments, assignment, status and priority | 46 | 46 | 0 |
| test_dashboard.py | Dashboard calculations and role-based data | 21 | 21 | 0 |
| test_admin_and_export.py | CSV export and administrator user management | 31 | 31 | 0 |
| test_qa_backend_rules.py | Edge cases for users, tickets, comments and activity logs | 43 | 43 | 0 |
| test_qa_priority_statistics_export.py | Priority keywords and time thresholds, statistics against hand-calculated values, CSV content | 30 | 30 | 0 |
| test_qa_workflows.py | End-to-end workflows and dashboard figures compared with SQL | 9 | 9 | 0 |
| test_qa_targeted_fixes.py | Password, keyword matching, Turkish search, agent selection and missing-username fixes | 19 | 19 | 0 |
| **Total** | | **273** | **273** | **0** |

### Latest Verified Test Output

```text
Ran 273 tests in 120.661s

OK
```

The 14 backend integration scenarios cover ticket creation, assignment validation, comments, first response tracking, closing, permission checks, activity history and transaction rollback between `database.py`, `src/users.py`, `src/tickets.py`, `src/comments.py` and `src/activity_log.py`.

### Additional quality-assurance coverage

The `test_qa_*.py` files add edge-case and end-to-end checks:

- **Users:** blank and whitespace-only usernames and passwords, the 8-character boundary, Unicode usernames, duplicate registration without side effects, and missing usernames.
- **Tickets:** every allowed and forbidden status transition, close → reopen → close timestamps, reassignment, and no duplicate activity records for repeated changes.
- **Rollback:** status, priority, assignment and comment changes are fully undone when the activity log cannot be written.
- **Comments:** first response time is set only by the first staff reply and survives reopening.
- **Priority:** every keyword, Turkish capital letters, whole-word matching, precedence, the exact 24-hour and 48-hour thresholds, and time zones.
- **Statistics:** averages and rounding checked against hand-calculated values, plus invalid and negative durations, mixed time zones and SQLite rows.
- **CSV:** commas, quotes, line breaks, Turkish characters, empty values and column order.
- **Search:** Turkish capitalization, combined with filters, role visibility and CSV export.
- **End-to-end workflows:**
  - Requester registration through to ticket resolution.
  - Agent deactivation, which ends the agent's session while keeping their history.
  - Close, reopen, reply and close again.
  - Filtered lists matching the CSV export.
  - An empty database.
- **Dashboard:** figures compared with direct SQL queries after every kind of ticket change.

## Example output

After signing in, users see:

- **Dashboard:** summary cards, status and priority charts, response times and recent activity.
- **Tickets:** a searchable, filterable list. The search looks in titles and descriptions and ignores capitalization in English and Turkish: "şifre" finds "Şifre" and "yazıcı" finds "YAZICI". The letters I, İ, i and ı are treated as the same letter. Characters such as `%` and `_` are searched literally.
- **Ticket page:** the description, conversation, activity timeline and the actions the user's role allows.
- **Create ticket:** a form with category guidance.
- **Users (admin only):** search, role and status filters, account creation and deactivation.

Screenshots are not included in the repository at this time.

## Data

| Data / file | Source | Licence / terms of use |
|---|---|---|
| SQLite database | Created by us | Project-generated data |
| Sample user records | Created by us | Synthetic test data |
| Sample support tickets | Created by us | Synthetic test data |
| Ticket comments and activity logs | Created by us | Synthetic test data |

No real people's personal data, passwords, or health records are included in the shared sample dataset.

All demonstration and testing records are generated for educational purposes.

## Folder structure

```text
SE307-HelpDesk-Ticket-System/
│
├── README.md
├── requirements.txt
├── app.py                     # Flask application: routes, sessions, authorization
├── database.py                # SQLite connection and schema
├── seed_data.py               # Synthetic demo data
├── .gitignore
│
├── src/
│   ├── __init__.py
│   ├── users.py               # User accounts and authentication
│   ├── tickets.py             # Tickets, assignment and status workflow
│   ├── comments.py            # Ticket comments
│   ├── activity_log.py        # Ticket activity history
│   ├── priority.py            # Automatic priority rules
│   ├── statistics.py          # Response-time statistics
│   ├── export.py              # CSV generation
│   └── dashboard.py           # Dashboard data preparation
│
├── templates/
│   ├── base.html              # Signed-in layout (sidebar and header)
│   ├── auth_base.html         # Sign-in and registration layout
│   ├── _icons.html            # Icon and badge macros
│   ├── _flashes.html          # Notification messages
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── tickets.html
│   ├── create_ticket.html
│   ├── ticket_detail.html
│   ├── users.html
│   ├── create_user.html
│   └── error.html
│
├── static/
│   └── style.css
│
├── data/
│   └── .gitkeep               # helpdesk.db is created here (not tracked)
│
├── tests/
│   ├── test_database.py
│   ├── test_users.py
│   ├── test_integration.py
│   ├── test_statistics_automation.py
│   ├── test_backend_regression.py
│   ├── test_flask.py
│   ├── test_ticket_routes.py
│   ├── test_dashboard.py
│   ├── test_admin_and_export.py
│   ├── test_qa_backend_rules.py
│   ├── test_qa_priority_statistics_export.py
│   ├── test_qa_workflows.py
│   └── test_qa_targeted_fixes.py
│
├── docs/
│   ├── architecture.md
│   ├── team_roles.md
│   └── database_design.md
│
└── reports/
    └── .gitkeep
```

## Who did what

The table below describes each member's responsibilities and main files, based on the agreed team roles and the Git commit history.

| Member | Main responsibilities | Main files / parts |
|---|---|---|
| Selenur Yurdakul | Flask integration, dashboard, frontend coordination | `app.py`, `src/dashboard.py`, `templates/`, `static/`, `tests/test_flask.py`, `tests/test_ticket_routes.py`, `tests/test_dashboard.py`, `tests/test_admin_and_export.py`, `tests/test_backend_regression.py`, `tests/test_qa_*.py` |
| Yağmur Doğan | Database design, SQLite implementation, user management, automated testing, backend integration testing, demo data integration and verification, database documentation | `database.py`, `src/users.py`, `tests/test_database.py`, `tests/test_users.py`, `tests/test_integration.py`, `seed_data.py`, `docs/database_design.md` |
| Nisa Bahar Ciğer | Ticket management, comments, activity logging | `src/tickets.py`, `src/comments.py`, `src/activity_log.py` |
| Hasan Furkan Hendan | Response-time statistics, automatic priority rules, CSV export, initial demo ticket generation | `src/statistics.py`, `src/priority.py`, `src/export.py`, `tests/test_statistics_automation.py` |

### Selenur Yurdakul — application integration and frontend

Selenur built the web application on top of the team's backend modules. The business rules (ticket permissions, status transitions, comment rules, priority rules, statistics formulas and the database schema) remain the original implementations of the members listed above; Selenur's work calls them from the web layer.

- **Flask application:** routes, request handling and error pages (`app.py`).
- **Authentication integration:** sign-in, registration and sign-out pages using `src/users.py`.
- **Session management and CSRF protection:** per-session tokens, session reset on sign-in, and revalidation of the user on every request.
- **Application-level authorization:** role checks on every route, and requester-only views of their own tickets.
- **Frontend and responsive design:** all templates and `static/style.css`, for desktop, tablet and mobile.
- **Ticket management integration:** list, search and filters, creation, detail page, assignment, status and priority forms.
- **Comment and activity history integration:** the conversation view and activity timeline.
- **Dashboard (additional feature):** data processing in `src/dashboard.py` and dynamic SVG charts in `templates/dashboard.html`.
- **Statistics integration:** response and resolution times on the dashboard and ticket pages.
- **CSV export integration:** the export route, filters, formula protection and download headers, using `src/export.py`.
- **Admin user management interface:** user list, account creation and safe deactivation.
- **Backend compatibility repairs:**
  - Restored the activity logging functions that the other modules depend on.
  - Made `src/statistics.py` and `src/export.py` accept SQLite row objects and mixed-case status values.
- **Fixes found during quality-assurance testing:**
  - `src/priority.py`: Turkish capital letters and whole-word keyword matching.
  - `src/users.py`: rejecting whitespace-only passwords and handling missing usernames.

  The keyword lists, validation rules and other business rules are unchanged.
- **Automated tests:**
  - Application and regression tests: `test_flask.py`, `test_ticket_routes.py`, `test_dashboard.py`, `test_admin_and_export.py`, `test_backend_regression.py`.
  - Quality-assurance tests: `test_qa_backend_rules.py`, `test_qa_priority_statistics_export.py`, `test_qa_workflows.py`, `test_qa_targeted_fixes.py`.

Every member commits their own work using their own GitHub account. Some commits appear under different Git author names (for example a full name and a GitHub username), depending on each member's local Git configuration.

### GitHub branches

| Member | Branch |
|---|---|
| Selenur Yurdakul | `feature/selenur-dashboard` |
| Yağmur Doğan | `feature/yagmur-database` |
| Nisa Bahar Ciğer | `feature/nisa-tickets` |
| Hasan Furkan Hendan | `feature/hasan-statistics` |

Completed features are submitted through pull requests for review before merging into the `main` branch.

### Collaboration Workflow

The team follows a feature-based development workflow:

1. Develop assigned features in individual branches.
2. Test implemented functionality locally.
3. Create meaningful Git commits.
4. Push changes to the corresponding remote branch.
5. Open a pull request for team review.
6. Review code and verify module compatibility.
7. Resolve identified issues.
8. Merge approved changes into the main branch.
9. Run integration tests after combining modules.

## External code, libraries and AI tools

| What | Used for |
|---|---|
| Python | Application logic |
| Flask | Web application framework |
| Jinja2 | HTML templates (Flask dependency) |
| SQLite | Database storage |
| Werkzeug | Password hashing and verification (Flask dependency) |
| unittest | Automated testing |
| HTML, CSS and SVG | User interface and charts |
| Git and GitHub | Version control and collaboration |

The interface uses no external CSS, JavaScript or chart libraries. Icons are inline SVG drawn in `templates/_icons.html`.

### AI tools

The team used AI assistants during development:

- **ChatGPT:** general development assistance when needed during the project.
- **Claude Code (Anthropic):** used in the Flask integration and frontend work for code generation, debugging, writing automated tests, UI refinement, code review and documentation.

AI-generated code and text were reviewed, tested and adjusted by the team members. The project is not presented as entirely manually written. Each member is responsible for, and able to explain, the code in their area.

## Reports and video

- **Final report:** To be added.
- **Presentation video:** To be added. Every group member will participate.

## Project status

**Current stage:** Implementation complete; final documentation, report and presentation in preparation.

### Completed

- [x] Repository creation, folder structure and team planning
- [x] GitHub branch creation
- [x] Architecture and database design documentation
- [x] SQLite database implementation
- [x] User management, password hashing and authentication
- [x] Account deactivation
- [x] Ticket management, comments and activity logging
- [x] Automatic priority rules
- [x] Response-time statistics
- [x] CSV export
- [x] Synthetic demo data generation
- [x] Flask application integration
- [x] Session management and CSRF protection
- [x] Application-level authorization
- [x] Frontend and responsive interface
- [x] Administrator user management
- [x] Dashboard and ticket overview (pending instructor approval)
- [x] Full application integration testing (273 automated tests passing)
- [x] Clean environment installation verified on Windows (Python 3.13.14)

### Remaining

- [ ] Instructor approval of the dashboard as the additional feature
- [ ] Application screenshots
- [ ] Final report
- [ ] Presentation video
