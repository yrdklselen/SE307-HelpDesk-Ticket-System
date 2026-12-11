
# SE307-28 Help-Desk Ticket System

**Course:** SE307 Programming with Python · Fall 2026–27  
**Topic code:** SE307-28  
**Working as:** Group (4 members)  
**Agreed extra feature(s):** Dashboard and ticket overview (pending instructor approval)

## Members

| Name | Student no. | GitHub username |
|---|---|---|
| Selenur Yurdakul | 230201066 | @yrdklselen |
<<<<<<< HEAD
| Yağmur Doğan | 230201054 | @nisabaharciger |
| Nisa Bahar Ciğer | 230201076 | @Yağmur-Doğan |
=======
| Yağmur Doğan | 230201054 | @Yağmur-Doğan |
| Nisa Bahar Ciğer | 230201076 | @nisabaharciger |
>>>>>>> origin/main
| Hasan Furkan Hendan | 230201031 | @Furkanhendan |

## What the project does

The Help-Desk Ticket System is a web-based application designed to help users report and manage technical support requests.

Users will be able to create support tickets, view their status, and add comments. The system will support user roles, ticket searching and filtering, and activity tracking.

Additional planned features include response-time statistics, automatic ticket priority rules, and CSV export. A dashboard is also proposed as an additional feature, subject to instructor approval.

The application will be developed using Python, Flask, and SQLite.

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

Windows:

```bash
.venv\Scripts\activate
```

macOS / Linux:

```bash
source .venv/bin/activate
```

**5. Install the required libraries**

```bash
pip install -r requirements.txt
```

**6. Run the application**

```bash
python app.py
```

Note: The application is currently in the planning and architecture stage. The run instructions will be verified after implementation.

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

```text
SE307-HelpDesk-Ticket-System/
│
├── README.md
├── requirements.txt
├── app.py
├── database.py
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
│   └── .gitkeep
│
├── docs/
│   ├── architecture.md
│   └── team_roles.md
│
└── reports/
    └── .gitkeep
```

## Who did what

The following table shows the planned responsibilities of each team member. Actual contributions will be updated during development and must match the Git commit history.

| Member | Main responsibilities | Main files / parts |
|---|---|---|
| Selenur Yurdakul | Flask integration, dashboard, frontend coordination | `app.py`, `src/dashboard.py`, `templates/`, `static/` |
| Yağmur Doğan | SQLite database, user management, user roles | `database.py`, `src/users.py` |
| Nisa Bahar Ciğer | Ticket management, comments, activity logging | `src/tickets.py`, `src/comments.py`, `src/activity_log.py` |
| Hasan Furkan Hendan | Response-time statistics, automatic priority rules, CSV export | `src/statistics.py`, `src/priority.py`, `src/export.py` |

Every member will commit their own work using their own GitHub account.

### GitHub branches

| Member | Branch |
|---|---|
| Selenur Yurdakul | `feature/selenur-dashboard` |
| Yağmur Doğan | `feature/yagmur-database` |
| Nisa Bahar Ciğer | `feature/nisa-tickets` |
| Hasan Furkan Hendan | `feature/hasan-statistics` |

All completed features will be reviewed before merging into the `main` branch.

## External code, libraries and AI tools

| What | Used for | Where |
|---|---|---|
| Python | Application logic | Python source files |
| Flask | Web application framework | `app.py` and related modules |
| SQLite | Database storage | `database.py` |
| HTML and CSS | User interface | `templates/`, `static/` |
| Git and GitHub | Version control and collaboration | Repository |
| ChatGPT | Assistance with project planning, architecture, documentation, and explanations | `README.md`, `docs/` |

Any additional external code, libraries, or AI-assisted contributions will be documented during development.

## Reports and video

- **Interim report (Week 10):** To be added.
- **Final report:** To be added.
- **Presentation video:** To be added. Every group member will participate.

## Project status

**Current stage:** Project architecture and planning.

Completed:
- Repository creation
- Initial folder structure
- Team responsibility planning
- GitHub branch creation
- Initial architecture documentation

Next steps:
- Database schema design
- Module interface planning
- Flask application development
- Feature implementation
- Integration and testing
- Reports and presentation

