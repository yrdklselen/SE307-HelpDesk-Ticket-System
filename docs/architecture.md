# SE307 - Help-Desk Ticket System

## 1. Project Overview

The Help-Desk Ticket System is a web application developed using Python, Flask, and SQLite.

The system allows users to create support tickets and allows support staff to manage, assign, comment on, and close these tickets.

## 2. Technologies

- **Python:** Main programming language.
- **Flask:** Web application framework.
- **SQLite:** Database management.
- **HTML:** Web page structure.
- **CSS:** Web page styling.
- **GitHub:** Version control and team collaboration.

## 3. System Architecture

The application consists of three main layers:

### Frontend
The frontend contains HTML and CSS files. Users interact with the system through web pages.

### Backend
The backend is developed using Python and Flask. It handles ticket operations, user roles, business rules, and statistics.

### Database
SQLite stores users, tickets, comments, and activity logs.

## 4. Main Modules

| File | Responsibility |
|---|---|
| `app.py` | Starts the Flask application and handles web routes. |
| `database.py` | Manages SQLite database connections. |
| `src/users.py` | Manages users and roles. |
| `src/tickets.py` | Manages support tickets and their statuses. |
| `src/comments.py` | Manages ticket comments. |
| `src/activity_log.py` | Records ticket activities. |
| `src/priority.py` | Implements automatic priority rules. |
| `src/statistics.py` | Calculates response-time statistics. |
| `src/export.py` | Exports ticket data to CSV. |
| `src/dashboard.py` | Prepares dashboard statistics. |

## 5. Database Design

The planned database contains four main tables:

- **users:** Stores user information and roles.
- **tickets:** Stores support requests, priorities, statuses, assignments, and timestamps.
- **comments:** Stores comments related to tickets.
- **activity_logs:** Stores the history of ticket operations.

## 6. Ticket Workflow

1. A user creates a support ticket.
2. The ticket receives an initial status of Open.
3. The system determines the ticket priority using predefined rules.
4. Support staff assigns the ticket to a staff member.
5. The assigned staff member works on the ticket and adds comments.
6. The ticket status changes to In Progress.
7. After resolving the problem, the ticket is marked as Closed.
8. Important actions are recorded in the activity log.

## 7. Planned Features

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

### Proposed Additional Feature
- Dashboard with ticket statistics and charts

The additional feature requires written agreement with the instructor.

## 8. Team Collaboration

Each team member develops their assigned module in a separate Git branch.

All changes will be reviewed and integrated into the main branch.

## 9. Project Status

This document describes the planned architecture. The application modules and features will be implemented and tested during development.