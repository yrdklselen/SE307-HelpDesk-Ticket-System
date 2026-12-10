# SE307-28 - Database Design

## 1. Overview

The Help-Desk Ticket System uses SQLite as its relational database.

The database consists of four main tables:

- users
- tickets
- comments
- activity_logs

The design aims to ensure data integrity, secure user management, ticket tracking, and reliable activity history.

## 2. Users Table

Stores user accounts and roles.

| Column | Data Type | Constraints |
|---|---|---|
| id | INTEGER | PRIMARY KEY |
| username | TEXT | NOT NULL, UNIQUE |
| password_hash | TEXT | NOT NULL |
| role | TEXT | NOT NULL, CHECK |
| is_active | INTEGER | NOT NULL, DEFAULT 1, CHECK |
| created_at | TEXT | NOT NULL |

### User Roles

- requester
- agent
- admin

### Business Rules

- Usernames must be unique.
- Passwords must be securely hashed.
- Only synthetic demo accounts will be used.
- User accounts are deactivated instead of deleted.
- is_active must be either 0 or 1.

## 3. Tickets Table

Stores technical support requests.

| Column | Data Type | Constraints |
|---|---|---|
| id | INTEGER | PRIMARY KEY |
| title | TEXT | NOT NULL |
| description | TEXT | NOT NULL |
| category | TEXT | NOT NULL, CHECK |
| priority | TEXT | NOT NULL, CHECK |
| status | TEXT | NOT NULL, DEFAULT 'open', CHECK |
| created_by | INTEGER | FOREIGN KEY, NOT NULL |
| assigned_to | INTEGER | FOREIGN KEY, NULL allowed |
| created_at | TEXT | NOT NULL |
| updated_at | TEXT | NOT NULL |
| first_response_at | TEXT | NULL allowed |
| closed_at | TEXT | NULL allowed |

### Ticket Categories

- hardware
- software
- network
- account
- other

### Priority Levels

- low
- medium
- high
- critical

### Ticket Statuses

- open
- in_progress
- closed

### Business Rules

- Every ticket starts with the open status.
- A new ticket may initially be unassigned.
- Tickets can only be assigned to active support agents.
- Initial priority is determined by automatic priority rules.
- Ticket status follows the defined workflow.
- Tickets are closed instead of physically deleted.
- The first staff response and closing times are recorded.

## 4. Comments Table

Stores communication between users and support staff.

| Column | Data Type | Constraints |
|---|---|---|
| id | INTEGER | PRIMARY KEY |
| ticket_id | INTEGER | FOREIGN KEY, NOT NULL |
| user_id | INTEGER | FOREIGN KEY, NOT NULL |
| content | TEXT | NOT NULL |
| created_at | TEXT | NOT NULL |

### Business Rules

- Empty comments are not allowed.
- Requesters can only comment on their own tickets.
- Closed tickets cannot receive new comments.
- Existing comments cannot be edited or deleted.
- The first agent or admin response sets first_response_at.
- Subsequent responses do not overwrite first_response_at.

## 5. Activity Logs Table

Records important ticket operations.

| Column | Data Type | Constraints |
|---|---|---|
| id | INTEGER | PRIMARY KEY |
| ticket_id | INTEGER | FOREIGN KEY, NOT NULL |
| user_id | INTEGER | FOREIGN KEY, NULL allowed |
| action | TEXT | NOT NULL, CHECK |
| old_value | TEXT | NULL allowed |
| new_value | TEXT | NULL allowed |
| created_at | TEXT | NOT NULL |

### Supported Actions

- ticket_created
- ticket_updated
- ticket_assigned
- status_changed
- priority_changed
- comment_added

### Business Rules

- Activity records cannot be edited or deleted.
- Automated system actions may have a NULL user_id.
- Ticket changes and their activity records must be saved within the same database transaction.

## 6. Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ TICKETS : creates
    USERS o|--o{ TICKETS : assigned_to
    USERS ||--o{ COMMENTS : writes
    USERS o|--o{ ACTIVITY_LOGS : performs
    TICKETS ||--o{ COMMENTS : contains
    TICKETS ||--o{ ACTIVITY_LOGS : records

    USERS {
        INTEGER id PK
        TEXT username UK
        TEXT password_hash
        TEXT role
        INTEGER is_active
        TEXT created_at
    }

    TICKETS {
        INTEGER id PK
        TEXT title
        TEXT description
        TEXT category
        TEXT priority
        TEXT status
        INTEGER created_by FK
        INTEGER assigned_to FK
        TEXT created_at
        TEXT updated_at
        TEXT first_response_at
        TEXT closed_at
    }

    COMMENTS {
        INTEGER id PK
        INTEGER ticket_id FK
        INTEGER user_id FK
        TEXT content
        TEXT created_at
    }

    ACTIVITY_LOGS {
        INTEGER id PK
        INTEGER ticket_id FK
        INTEGER user_id FK
        TEXT action
        TEXT old_value
        TEXT new_value
        TEXT created_at
    }
```

## 7. Database Relationships

| Parent Table | Foreign Key | Relationship |
|---|---|---|
| users | tickets.created_by | One-to-Many |
| users | tickets.assigned_to | One-to-Many (optional assignment) |
| users | comments.user_id | One-to-Many |
| users | activity_logs.user_id | One-to-Many (optional actor) |
| tickets | comments.ticket_id | One-to-Many |
| tickets | activity_logs.ticket_id | One-to-Many |

## 8. Data Integrity and Security

- Enable SQLite foreign key enforcement.
- Use parameterized SQL queries.
- Store password hashes instead of plaintext passwords.
- Validate user input before database operations.
- Enforce role-based access control.
- Use database transactions for related operations.
- Store timestamps consistently in UTC.
- Use lowercase values for roles, categories, priorities, and statuses.
- Use only synthetic test data.

## 9. Database Summary

- Total tables: 4
- Total columns: 30
- Primary keys: 4
- Foreign keys: 6

## 10. Implementation Status

The database schema and core user management module have been implemented.

### Completed Components

- SQLite database initialization
- Database connection management
- Four relational database tables
- Foreign key enforcement
- Database constraints and input validation
- Secure password hashing
- User registration and authentication
- User lookup by ID and username
- Account deactivation
- Automated database and user management tests
- Synthetic demo user generation

### Pending Components

- Integration with ticket management
- Integration with comments and activity logging
- Integration with statistics and automatic priority rules
- Flask session management and role-based access control
- Demo ticket and comment generation
- End-to-end integration testing

## 11. User Management Module

The user management functions are implemented in `src/users.py`.

| Function | Purpose |
|---|---|
| create_user | Creates a user with a securely hashed password |
| get_user_by_id | Retrieves a user by ID |
| get_user_by_username | Retrieves a user by username |
| authenticate_user | Validates login credentials |
| deactivate_user | Deactivates a user account |

### Security Measures

- Passwords are hashed using Werkzeug.
- Password hashes are excluded from public user results.
- Usernames must be unique and non-empty.
- Passwords must contain at least eight characters.
- Only valid user roles are accepted.
- Inactive users cannot authenticate.
- SQL queries use parameterized statements.

Application-level authorization must be enforced during Flask integration.

## 12. Automated Testing

Automated tests are implemented using Python's unittest module.

| Test File | Number of Tests | Result |
|---|---:|---|
| tests/test_database.py | 6 | Passed |
| tests/test_users.py | 19 | Passed |
| Total | 25 | Passed |

### Database Tests

- Database table creation
- Foreign key enforcement
- Invalid foreign key rejection
- Duplicate username rejection
- Invalid user role rejection
- Default user values

### User Management Tests

- User registration
- Password hashing
- Input validation
- Duplicate username handling
- User lookup
- Authentication
- Account deactivation
- Inactive account login prevention

Tests use temporary databases to avoid modifying the application database.

### Running the Tests

Run the database tests:

```bash
python -m unittest discover -s tests -p "test_database.py" -v
```

Run the user management tests:

```bash
python -m unittest discover -s tests -p "test_users.py" -v
```

Run all available tests:

```bash
python -m unittest discover -s tests -v
```

### Test Results

As of December 10, 2026, all 25 database and user management tests passed successfully.

Full application integration testing is still pending.

## 13. Demo Data Generation

The `seed_data.py` script creates synthetic demo user accounts.

Run the script from the project root:

```bash
python seed_data.py
```

### Demo User Distribution

| Role | Number of Users |
|---|---:|
| admin | 1 |
| agent | 2 |
| requester | 3 |
| Total | 6 |

### Seeding Behavior

- Initializes the database if necessary.
- Creates users through the existing user management module.
- Stores hashed passwords.
- Skips existing demo usernames.
- Does not delete existing records.
- Can be executed repeatedly without creating duplicate users.

The demo credentials are intended exclusively for local development, testing, and project demonstrations.

The generated SQLite database file is excluded from Git.

Demo tickets, comments, and activity records will be added after the related modules are integrated.

## 14. Module Integration Guidelines

All modules must follow the shared database schema.

- Use the existing get_connection() function.
- Use the documented table and column names.
- Use lowercase role, category, priority, and status values.
- Store timestamps consistently in UTC.
- Use parameterized SQL queries.
- Respect foreign key constraints.
- Close database connections after use.
- Use transactions for related database operations.
- Enforce the documented business rules.
- Do not expose password hashes.
- Coordinate database schema changes with the team.

SQLite Row objects should be converted to dictionaries when required by modules that expect dictionary inputs.

## 15. Implementation Responsibility

Database design, SQLite implementation, user management,
automated database and user tests, and demo user generation
were implemented by Yağmur Doğan.

Related files:

- database.py
- src/users.py
- tests/test_database.py
- tests/test_users.py
- seed_data.py
- docs/database_design.md

The implementation is maintained through Git commits and
pull requests in the shared project repository.