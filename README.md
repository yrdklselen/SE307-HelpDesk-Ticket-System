# SE307-28 Help-Desk Ticket System

**Course:** SE307 Programming with Python · Fall 2026–27  
**Topic code:** SE307-28  
**Working as:** Group (4 members)  
**Agreed extra feature(s):** Dashboard and ticket overview (pending instructor approval)

## Members

| Name | Student no. | GitHub username |
|---|---|---|
| Selenur Yurdakul | 230201066 | @yrdklselen |
| Yağmur Doğan | 230201054 | @Yağmur-Doğan |
| Nisa Bahar Ciğer | 230201076 | @nisabaharciger |
| Hasan Furkan Hendan | 230201031 | @Furkanhendan |

## What the project does

The Help-Desk Ticket System is a web-based application designed to help users report and manage technical support requests.

The system is designed to support:

- User registration and authentication
- Role-based access control
- Ticket creation and management
- Ticket assignment and status tracking
- Ticket searching and filtering
- Comments and activity history
- Response-time statistics
- Automatic ticket priority rules
- CSV export
- Dashboard and ticket overview (pending instructor approval)

The application uses Python, Flask, and SQLite.

## Technologies

| Technology | Purpose |
|---|---|
| Python | Application and backend logic |
| Flask | Web application framework |
| SQLite | Relational database |
| Werkzeug | Secure password hashing |
| HTML and CSS | User interface |
| unittest | Automated testing |
| Git and GitHub | Version control and collaboration |

## How to install and run

### Option A — Google Colab

This project is designed as a Flask web application and is intended to run locally. A Google Colab notebook is not currently included.

### Option B — On your computer

**1. Clone the repository**

```bash
git clone https://github.com/yrdklselen/SE307-HelpDesk-Ticket-System.git
```

**2. Open the project folder**

```bash
cd SE307-HelpDesk-Ticket-System
```

**3. Create a virtual environment**

```bash
python -m venv .venv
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

**5. Install the required libraries**

```bash
pip install -r requirements.txt
```

**6. Initialize the database and generate demo users**

```bash
python seed_data.py
```

**7. Run the application**

```bash
python app.py
```

Note: The database and user management modules have been implemented. Full Flask application integration is still in progress. The complete application run instructions will be verified after integration.

## Database

The project uses SQLite to store application data.

The database consists of four main tables:

| Table | Purpose |
|---|---|
| users | User accounts, roles, and account status |
| tickets | Technical support requests |
| comments | Communication between users and support staff |
| activity_logs | Ticket operation history |

The database includes:

- Primary and foreign key constraints
- Unique usernames
- Secure password hashing
- Input validation
- Account deactivation
- Parameterized SQL queries
- UTC timestamps

Detailed database documentation:

[Database Design](docs/database_design.md)

## Demo Data

The project uses synthetic data for development and testing.

To generate demo user accounts:

```bash
python seed_data.py
```

### Demo User Distribution

| Role | Number of Users |
|---|---:|
| Admin | 1 |
| Agent | 2 |
| Requester | 3 |
| Total | 6 |

Demo usernames and passwords are defined in `seed_data.py`.

These credentials are intended exclusively for local development, testing, and project demonstrations.

The script can be executed multiple times without creating duplicate users.

The generated SQLite database is excluded from version control.

Demo tickets and comments will be added after module integration.

## Automated Testing

The project uses Python's built-in unittest framework.

### Run all available tests

```bash
python -m unittest discover -s tests -v
```

### Run database tests

```bash
python -m unittest discover -s tests -p "test_database.py" -v
```

### Run user management tests

```bash
python -m unittest discover -s tests -p "test_users.py" -v
```

### Verified Test Results

| Test File | Number of Tests | Result |
|---|---:|---|
| test_database.py | 6 | Passed |
| test_users.py | 19 | Passed |
| Total | 25 | Passed |

All 25 database and user management tests passed on December 10, 2026.

Tests use temporary databases to avoid modifying the application database.

Additional module and integration tests will be completed during development.

## Example output

The planned application will include:

- A homepage
- User login and role management
- Ticket creation and management
- Ticket status tracking
- Ticket searching and filtering
- Comments and activity history
- Response-time statistics
- Automatic priority assignment
- CSV export
- Dashboard and ticket overview (pending approval)

Screenshots of the working application will be added after implementation.

## Data

| Data / file | Source | Licence / terms of use |
|---|---|---|
| SQLite database | Created by us | Project-generated data |
| Sample user records | Created by us | Synthetic test data |
| Sample support tickets | Created by us | Synthetic test data |
| Ticket comments and activity logs | Created by us | Synthetic test data |

No real people's personal data, passwords, or health records will be included in the shared sample dataset.

## Folder structure

The following structure includes implemented and planned project files. Some files are still under development.

```text
SE307-HelpDesk-Ticket-System/
│
├── README.md
├── requirements.txt
├── app.py
├── database.py
├── seed_data.py
├── .gitignore
│
├── src/
│   ├── __init__.py
│   ├── users.py
│   ├── tickets.py
│   ├── comments.py
│   ├── activity_log.py
│   ├── priority.py
│   ├── statistics.py
│   ├── export.py
│   └── dashboard.py
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── tickets.html
│   └── dashboard.html
│
├── static/
│   └── style.css
│
├── data/
│   └── .gitkeep
│
├── tests/
│   ├── test_database.py
│   ├── test_users.py
│   └── test_statistics_automation.py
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

The following table describes team responsibilities and development contributions. Actual contributions will be updated throughout the project and must match the Git commit history.

| Member | Main responsibilities | Main files / parts |
|---|---|---|
| Selenur Yurdakul | Flask integration, dashboard, frontend coordination | `app.py`, `src/dashboard.py`, `templates/`, `static/` |
| Yağmur Doğan | Database design, SQLite implementation, user management, automated testing, demo user generation, database documentation | `database.py`, `src/users.py`, `tests/test_database.py`, `tests/test_users.py`, `seed_data.py`, `docs/database_design.md` |
| Nisa Bahar Ciğer | Ticket management, comments, activity logging | `src/tickets.py`, `src/comments.py`, `src/activity_log.py` |
| Hasan Furkan Hendan | Response-time statistics, automatic priority rules, CSV export | `src/statistics.py`, `src/priority.py`, `src/export.py`, `tests/test_statistics_automation.py` |

Every member commits their own work using their own GitHub account.

### GitHub branches

| Member | Branch |
|---|---|
| Selenur Yurdakul | `feature/selenur-dashboard` |
| Yağmur Doğan | `feature/yagmur-database` |
| Nisa Bahar Ciğer | `feature/nisa-tickets` |
| Hasan Furkan Hendan | `feature/hasan-statistics` |

Completed features are submitted through pull requests for review before merging into the `main` branch.

## External code, libraries and AI tools

| What | Used for |
|---|---|
| Python | Application logic |
| Flask | Web application framework |
| SQLite | Database storage |
| Werkzeug | Password hashing and verification |
| unittest | Automated testing |
| HTML and CSS | User interface |
| Git and GitHub | Version control and collaboration |

ChatGPT was used for assistance when needed during the project.

Any additional external resources will be documented during development.

## Reports and video

- **Final report:** To be added.
- **Presentation video:** To be added. Every group member will participate.

## Project status

**Current stage:** Module development and integration.

### Completed

- [x] Repository creation
- [x] Initial folder structure
- [x] Team responsibility planning
- [x] GitHub branch creation
- [x] Initial architecture documentation
- [x] Database schema design
- [x] SQLite database implementation
- [x] User management module
- [x] Password hashing and authentication
- [x] Account deactivation
- [x] Database and user management tests
- [x] Synthetic demo user generation
- [x] Database implementation documentation

### In Progress

- [ ] Ticket management
- [ ] Comments and activity logging
- [ ] Automatic priority rules
- [ ] Response-time statistics
- [ ] CSV export
- [ ] Flask application integration
- [ ] Frontend development
- [ ] Dashboard implementation

### Remaining

- [ ] Module compatibility verification
- [ ] Demo ticket and comment generation
- [ ] Full application integration testing
- [ ] Final documentation
- [ ] Final report
- [ ] Presentation video