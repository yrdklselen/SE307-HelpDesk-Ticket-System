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
- Initial priority is intended to be determined by automatic priority rules.
- Ticket status follows the defined workflow.
- Tickets are closed instead of physically deleted.
- The first staff response and closing times are recorded.

Automatic priority assignment is integrated into ticket creation when no explicit priority is provided. Further rule validation is pending.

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
- Existing comments cannot be edited or deleted through the application.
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

- Activity records must not be edited or deleted through the application.
- Automated system actions may have a NULL user_id.
- Ticket changes and their activity records must be saved within the same database transaction.
- Failed operations must not leave inconsistent records in the database.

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

The database and backend modules follow these design requirements:

- Enable SQLite foreign key enforcement.
- Use parameterized SQL queries.
- Store password hashes instead of plaintext passwords.
- Validate user input before database operations.
- Enforce role-based access control.
- Use database transactions for related operations.
- Roll back failed database operations.
- Store timestamps consistently in UTC.
- Use lowercase values for roles, categories, priorities, and statuses.
- Prevent inactive users from authenticating.
- Prevent ticket assignments to inactive agents.
- Use only synthetic test data.

Selected backend permission checks have been implemented and tested.

Full application-level authorization and session security must be verified during Flask integration.

## 9. Database Summary

| Property | Count |
|---|---:|
| Total tables | 4 |
| Total columns | 30 |
| Primary keys | 4 |
| Foreign keys | 6 |

## 10. Implementation Status

The database schema, user management module, core ticket management, comments, and activity logging modules have been implemented.

Core interactions between these modules have been verified through automated integration tests.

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
- Synthetic demo user, ticket, comment, and activity record generation
- Core ticket management integration
- Comments and activity logging integration
- Active agent assignment verification
- First response timestamp verification
- Backend integration testing
- Transaction rollback verification

### Pending Components

- Statistics integration and automatic priority rule validation
- CSV export integration
- Flask session management
- Application-level authorization
- Final demo data verification during application integration
- Full application integration testing
- End-to-end workflow verification

## 11. User Management Module

The user management functions are implemented in `src/users.py`.

### Available Functions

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
- User accounts are deactivated instead of physically deleted.

Application-level authorization must be enforced during Flask integration.

## 12. Automated Testing

Automated tests are implemented using Python's built-in unittest module.

The tests verify database constraints, user management functionality, and interactions between backend modules.

### Test Summary

| Test File | Number of Tests | Passed | Failed |
|---|---:|---:|---:|
| tests/test_database.py | 6 | 6 | 0 |
| tests/test_users.py | 19 | 19 | 0 |
| tests/test_integration.py | 14 | 14 | 0 |
| Statistics and automation | 4 | 4 | 0 |
| Total | 43 | 43 | 0 |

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
- Username validation
- Password validation
- Duplicate username handling
- User role validation
- Username whitespace handling
- User lookup by ID
- User lookup by username
- Nonexistent user lookup
- Authentication with valid credentials
- Authentication with invalid credentials
- Authentication with empty credentials
- Account deactivation
- Repeated account deactivation prevention
- Inactive account login prevention

### Test Environment

Tests use isolated temporary SQLite databases.

Each test environment is created independently of the application database.

This approach prevents automated tests from modifying existing application records or demo users.

### Running the Tests

Run the database tests:

```bash
python -m unittest discover -s tests -p "test_database.py" -v
```

Run the user management tests:

```bash
python -m unittest discover -s tests -p "test_users.py" -v
```

Run the backend integration tests:

```bash
python -m unittest discover -s tests -p "test_integration.py" -v
```

Run all available tests:

```bash
python -m unittest discover -s tests -v
```

### Test Results

All 43 available automated tests passed successfully.

Latest verified test output:

```text
Ran 43 tests in 18.131s

OK
```

Detailed backend integration test coverage is provided in Section 16.

Full application integration testing is still pending.

## 13. Demo Data Generation

The `seed_data.py` script creates synthetic users, tickets, comments, and activity records.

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

### Demo User Accounts

| Username | Role |
|---|---|
| demo_admin | admin |
| demo_agent1 | agent |
| demo_agent2 | agent |
| demo_requester1 | requester |
| demo_requester2 | requester |
| demo_requester3 | requester |

Demo passwords are defined in `seed_data.py`.

These credentials are intended exclusively for local development, testing, and project demonstrations.

They must not be used in a production environment.

### Seeding Behavior

- Initializes the database if necessary.
- Creates users through the existing user management module.
- Stores hashed passwords.
- Skips existing demo usernames.
- Does not delete existing records.
- Can be executed repeatedly without duplicating demo users or tickets.

### Verified Seeding Results

| Execution | Created Users | Skipped Users |
|---|---:|---:|
| First execution | 6 | 0 |
| Second execution | 0 | 6 |

The seeding script was executed twice successfully.

The second execution confirmed that duplicate demo users are not created.

The generated SQLite database file is excluded from Git.

### Verified Demo Dataset

| Record Type | Count |
|---|---:|
| Users | 6 |
| Tickets | 10 |
| Comments | 8 |
| Activity logs | 34 |

### Ticket Status Distribution

| Status | Count |
|---|---:|
| open | 4 |
| in_progress | 3 |
| closed | 3 |

The combined seeding script was executed twice against a fresh temporary SQLite database. The second execution created no additional users, tickets, or comments. All record counts remained unchanged.

Ticket, comment, and activity record inserts use a shared transaction. User creation is handled separately through the user management module.

The combined demo script integrates the original demo user implementation by Yagmur Dogan and the initial demo ticket implementation by Hasan Furkan Hendan.

Existing records are preserved. The script does not migrate or repair previously generated legacy demo records.

Demo seeding was verified manually. Dedicated automated seed tests have not been added.

## 14. Module Integration Guidelines

All modules must follow the shared database schema.

### Database Access

- Use the existing get_connection() function.
- Use the documented table and column names.
- Use parameterized SQL queries.
- Respect foreign key constraints.
- Close database connections after use.
- Use transactions for related database operations.
- Roll back failed operations when necessary.

### Data Consistency

- Use lowercase role, category, priority, and status values.
- Store timestamps consistently in UTC.
- Enforce the documented business rules.
- Preserve first response timestamps.
- Maintain consistent ticket status and closing timestamps.
- Coordinate database schema changes with the team.

### Security

- Do not expose password hashes.
- Validate user input.
- Check account status before protected operations.
- Enforce role-based permissions.
- Use only synthetic demonstration and testing data.

### Module Compatibility

SQLite Row objects should be converted to dictionaries when required by modules that expect dictionary inputs.

Example:

```python
ticket_data = dict(ticket_row)
```

Ticket operations and their associated activity records must use the same database transaction.

Statistics, automatic priority rules, and CSV export must use the existing database field names and supported lowercase values.

Flask routes must enforce application-level access permissions before displaying or modifying protected records.

## 15. Implementation Responsibility

Database design, SQLite implementation, user management,
automated database and user tests, backend integration tests,
demo user generation, and database documentation
were implemented by Yağmur Doğan.

### Related Files

- database.py
- src/users.py
- tests/test_database.py
- tests/test_users.py
- tests/test_integration.py
- seed_data.py
- docs/database_design.md

### Development Contributions

- Designed the relational database schema.
- Defined table relationships and database constraints.
- Created the SQLite connection and initialization functions.
- Implemented secure user registration and authentication.
- Implemented user lookup and account deactivation.
- Developed automated database tests.
- Developed automated user management tests.
- Created the synthetic demo user generation script.
- Reviewed backend module compatibility.
- Developed backend integration tests.
- Verified transaction rollback behavior.
- Maintained database and project documentation.

The ticket management, comments, and activity logging modules were implemented by Nisa Bahar Ciğer.

The backend integration tests verify interactions with these modules without changing their implementation.

The implementation is maintained through Git commits and pull requests in the shared project repository.

## 16. Backend Integration Testing

Integration tests are implemented in `tests/test_integration.py`.

The tests verify the interaction between the database, user management, ticket management, comments, and activity logging modules.

### Integrated Modules

| Module | Responsibility |
|---|---|
| database.py | Database initialization and connection management |
| src/users.py | User creation and account management |
| src/tickets.py | Ticket creation, assignment, and status management |
| src/comments.py | Comment management and first response tracking |
| src/activity_log.py | Ticket activity history |

### Verified Integration Scenarios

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

### Verified Ticket Workflow

The integration tests verify the following core workflow:

```mermaid
flowchart TD
    A[Requester creates a ticket] --> B[Ticket saved with open status]
    B --> C[Ticket creation activity recorded]
    C --> D[Admin assigns ticket to an active agent]
    D --> E[Ticket status changed to in_progress]
    E --> F[Agent adds a response]
    F --> G[First response timestamp recorded]
    G --> H[Ticket status changed to closed]
    H --> I[Closing timestamp recorded]
    I --> J[Further comments are rejected]
```

The tested ticket operations generate the corresponding activity records.

### First Response Verification

The integration tests confirm that:

- Newly created tickets do not have a first response timestamp.
- Requester comments do not count as staff responses.
- The first agent response records first_response_at.
- Subsequent responses do not overwrite the original timestamp.

This behavior supports future response-time statistics calculations.

### Permission Verification

The integration tests confirm that:

- Tickets cannot be assigned to inactive agents.
- Requesters cannot assign tickets.
- Requesters cannot comment on another user's ticket.
- Closed tickets cannot receive new comments.

These tests verify selected backend permission checks.

Full application-level authorization must still be tested through Flask routes.

### Transaction and Rollback Verification

Ticket operations and activity logging must maintain database consistency.

The integration test simulates an activity logging failure during ticket creation.

The expected behavior is:

1. A ticket creation operation begins.
2. The ticket insert operation is executed.
3. The associated activity logging operation fails.
4. The database transaction is rolled back.
5. Neither the ticket nor an incomplete activity record remains in the database.

The rollback test passed successfully.

This confirms that the tested ticket creation operation does not leave inconsistent database records when activity logging fails.

### Running Integration Tests

```bash
python -m unittest discover -s tests -p "test_integration.py" -v
```

Latest verified integration test output:

```text
Ran 14 tests in 10.889s

OK
```

### Current Overall Test Results

| Test Category | Total | Passed | Failed |
|---|---:|---:|---:|
| Database | 6 | 6 | 0 |
| User management | 19 | 19 | 0 |
| Backend integration | 14 | 14 | 0 |
| Statistics and automation | 4 | 4 | 0 |
| Total | 43 | 43 | 0 |

All 43 currently available tests passed successfully.

The integration tests use isolated temporary databases without modifying the application database.

### Remaining Integration Work

- Automatic priority rule validation
- Response-time statistics integration
- CSV export integration
- Statistics and automation module testing
- Flask route testing
- Session management testing
- Application-level authorization testing
- Final demo data verification during application integration
- Full application workflow testing
- Clean environment installation and execution verification

The successful backend integration tests establish a verified foundation for further application development.

They do not yet establish that the complete Flask application or all planned project features are fully functional.
