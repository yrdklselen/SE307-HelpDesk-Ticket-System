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

**6. Initialize the database and generate demo data**

```bash
python seed_data.py
```

**7. Run the application**

```bash
python app.py
```

Note: The database, user management, core ticket management, comments, and activity logging modules have been implemented. Their core backend interactions have been tested successfully.

Full Flask application integration is still in progress. The complete application run instructions will be verified after integration.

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

### User Roles

| Role | Intended Responsibilities |
|---|---|
| Requester | Create support tickets, view their own tickets, and add comments |
| Agent | Manage support tickets, respond to requests, and update ticket status |
| Admin | Manage users, ticket assignments, and system operations |

Core backend permission checks have been implemented and tested for selected operations. Full application-level authorization will be verified during Flask integration.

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

The project uses synthetic data for development and testing.

To generate demo users, tickets, comments, and activity records:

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

These credentials are intended exclusively for local development, testing, and project demonstrations. They must not be used in a production environment.

The script can be executed repeatedly without duplicating demo users or tickets.

The generated SQLite database is excluded from version control.

On a fresh database, the script creates 6 users, 10 tickets, 8 comments, and 34 activity records. The ticket distribution is 4 open, 3 in_progress, and 3 closed. Two consecutive executions were verified successfully using a temporary database.

## Automated Testing

The project uses Python's built-in unittest framework to verify individual modules and their interactions.

Tests use isolated temporary SQLite databases to avoid modifying the application database.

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

### Run backend integration tests

```bash
python -m unittest discover -s tests -p "test_integration.py" -v
```

### Verified Test Results

| Test File | Number of Tests | Passed | Failed |
|---|---:|---:|---:|
| test_database.py | 6 | 6 | 0 |
| test_users.py | 19 | 19 | 0 |
| test_integration.py | 14 | 14 | 0 |
| test_statistics_automation.py | 4 | 4 | 0 |
| Total | 43 | 43 | 0 |

All 43 available automated tests passed successfully.

### Database Test Coverage

- Database table creation
- Foreign key enforcement
- Invalid foreign key prevention
- Unique username constraints
- Invalid user role prevention
- Default user values

### User Management Test Coverage

- User registration
- Username validation
- Password validation
- Password hashing
- Duplicate username prevention
- User role validation
- User lookup by ID
- User lookup by username
- Authentication with valid credentials
- Authentication with invalid credentials
- Account deactivation
- Inactive account authentication prevention

### Backend Integration Test Coverage

| No. | Test Scenario | Result |
|---:|---|---|
| 1 | Requester ticket creation | Passed |
| 2 | Correct ticket and user relationship | Passed |
| 3 | Activity log generation during ticket creation | Passed |
| 4 | Ticket assignment to an active agent | Passed |
| 5 | Inactive agent assignment prevention | Passed |
| 6 | Unauthorized requester assignment prevention | Passed |
| 7 | Agent comment creation | Passed |
| 8 | First response timestamp recording | Passed |
| 9 | First response timestamp preservation | Passed |
| 10 | Ticket closure | Passed |
| 11 | Closed ticket comment prevention | Passed |
| 12 | Unauthorized comment prevention | Passed |
| 13 | Complete ticket activity history | Passed |
| 14 | Transaction rollback on activity log failure | Passed |

The integration tests verify the interaction between:

- `database.py`
- `src/users.py`
- `src/tickets.py`
- `src/comments.py`
- `src/activity_log.py`

The rollback test verifies that a ticket is not saved when its associated activity log operation fails.

### Latest Verified Test Output

```text
Ran 43 tests in 18.131s

OK
```

These results verify the tested backend functionality.

Full Flask application integration, session management, application-level authorization, statistics, automatic priority rules, and CSV export require further integration testing.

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

All demonstration and testing records are generated for educational purposes.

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
│   ├── test_integration.py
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
| Yağmur Doğan | Database design, SQLite implementation, user management, automated testing, backend integration testing, demo data integration and verification, database documentation | `database.py`, `src/users.py`, `tests/test_database.py`, `tests/test_users.py`, `tests/test_integration.py`, `seed_data.py`, `docs/database_design.md` |
| Nisa Bahar Ciğer | Ticket management, comments, activity logging | `src/tickets.py`, `src/comments.py`, `src/activity_log.py` |
| Hasan Furkan Hendan | Response-time statistics, automatic priority rules, CSV export, initial demo ticket generation | `src/statistics.py`, `src/priority.py`, `src/export.py`, `tests/test_statistics_automation.py` |

Every member commits their own work using their own GitHub account.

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
- [x] Core ticket management implementation
- [x] Comments and activity logging implementation
- [x] Backend integration tests
- [x] Core database and ticket module compatibility verification
- [x] All 43 current automated tests passed

### In Progress

- [ ] Automatic priority rules validation and refinement
- [ ] Response-time statistics
- [ ] CSV export
- [ ] Flask application integration
- [ ] Frontend development
- [ ] Dashboard implementation

### Remaining

- [ ] Statistics and automation module compatibility verification
- [ ] Application-level authorization verification
- [ ] Flask session management testing
- [x] Demo ticket, comment, and activity record generation
- [ ] Full application integration testing
- [ ] Application screenshots
- [ ] Clean environment installation and execution verification
- [ ] Final documentation
- [ ] Final report
- [ ] Presentation video
