# Team Project Planner — Backend Assessment

A modular Python backend application for a Team Project Planner built with Django and a thread-safe JSON flat-file storage engine.

---

## 1. Project Overview

The Team Project Planner provides a structured system to manage users, teams, project boards, and tasks. It supports dual interaction interfaces:
1. **Direct Python Service Interface**: Concrete implementations extending the provided abstract base classes (`UserBase`, `TeamBase`, `ProjectBoardBase`) accepting and returning JSON strings for seamless integration with grading harnesses and automated evaluation test suites.
2. **Django HTTP REST API**: RESTful endpoints exposing all operations over HTTP with standard status codes, content negotiation, and error handling.

---

## 2. Key Features

- **User Management**:
  - Register users with unique usernames and display names.
  - List all registered users with creation timestamps.
  - Describe user details.
  - Update user display names while enforcing username immutability.
  - Retrieve all teams administered by or associated with a user.

- **Team Management**:
  - Create teams with unique names, descriptions, and assigned administrators.
  - List all teams and describe individual team details.
  - Update team metadata and reassign administrators.
  - Add and remove users with transactional request validation.
  - Enforce request-size limits (max 50 users per request) and team capacity limits (max 50 members total).
  - List all members of a team.

- **Project Board & Task Management**:
  - Create delivery project boards for specific teams with unique names per team.
  - Add tasks assigned to specific users on open boards with unique task titles per board.
  - Update task progress through valid workflow states (`OPEN`, `IN_PROGRESS`, `COMPLETE`).
  - Close boards with strict completion validation (all tasks must be `COMPLETE`).
  - List only active (`OPEN`) boards for a team.
  - Export comprehensive board and task summaries to formatted text files in the `out/` directory.

---

## 3. Technology Stack

- **Language**: Python 3.12.1
- **Framework**: Django 5.2.19
- **Persistence**: Custom JSON flat-file storage (no SQLite, PostgreSQL, MongoDB, or ORM models)
- **Concurrency**: Process-level re-entrant locking (`threading.RLock`) with directory-keyed registry
- **Testing**: Python `unittest` and Django test runners

---

## 4. Architecture & Design Principles

```text
Path A — HTTP API                         Path B — Direct Python Interface
─────────────────────────────────────     ────────────────────────────────
HTTP Client                               Direct Python Caller
     │                                              │
     ▼                                              │
┌────────────────────────────────────────┐          │
│  Django HTTP API Layer (views, urls)   │          │
│  - Method validation (GET, POST)       │          │
│  - JSON request/response handling      │          │
│  - Exception-to-HTTP status mapping    │          │
└──────────────────┬─────────────────────┘          │
                   │                                │
                   └──────────────┬─────────────────┘
                                  ▼
                   ┌────────────────────────────────────────┐
                   │  Domain Service Layer (services/)      │
                   │  - UserServiceImpl (UserBase)          │
                   │  - TeamServiceImpl (TeamBase)          │
                   │  - ProjectBoardServiceImpl (Base)      │
                   │  - Invariant validation & workflows    │
                   └──────────────┬─────────────────────────┘
                                  │
                                  ▼
                   ┌────────────────────────────────────────┐
                   │  Storage Manager Layer (storage/)      │
                   │  - BaseStorageManager (Interface)      │
                   │  - FileStorageManager (Concrete)       │
                   │  - Atomic replacement (os.replace)     │
                   │  - Directory-keyed RLock synchronization│
                   └──────────────┬─────────────────────────┘
                                  │
                                  ▼
                   ┌────────────────────────────────────────┐
                   │  Local File System (db/*.json, out/)   │
                   │  - users.json, teams.json              │
                   │  - boards.json, tasks.json             │
                   └────────────────────────────────────────┘
```

### Core Architecture Highlights
- **Direct Inheritance**: `UserServiceImpl`, `TeamServiceImpl`, and `ProjectBoardServiceImpl` directly inherit from their respective base classes without modifying base class code or signatures.
- **Single Responsibility & Separation of Concerns**: Views handle HTTP protocols; services enforce domain rules; the storage manager handles file I/O, atomicity, and concurrency.
- **Dependency Injection**: Services accept an optional `BaseStorageManager` instance, allowing clean isolation during unit tests via temporary directories.
- **Atomic File Writes**: File updates are staged using `tempfile.NamedTemporaryFile`, flushed and synced to disk (`os.fsync`), and atomically swapped into place via `os.replace`.
- **Process-Level Concurrency**: The directory-keyed `threading.RLock` registry synchronizes storage operations and business transactions between threads and storage manager instances within the same Python process, ensuring that all instances targeting the same directory serialize read-validate-modify-write workflows and preventing race conditions, duplicate creation, and lost updates. Cross-process file locking is not implemented.

---

## 5. Project Directory Structure

```text
factwise-python/
├── db/                                # Local JSON flat files (users, teams, boards, tasks)
├── out/                               # Target directory for exported board text files
├── planner_project/                   # Django project configuration
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py                    # Minimal configuration (no ORM, custom DB_DIR/OUT_DIR)
│   ├── urls.py                        # Root URL configuration pointing to planner_api
│   └── wsgi.py
├── planner_api/                       # Core application
│   ├── __init__.py
│   ├── apps.py
│   ├── urls.py                        # 18 REST endpoint definitions
│   ├── views.py                       # HTTP request handlers delegating to services
│   ├── services/                      # Concrete base class implementations
│   │   ├── __init__.py
│   │   ├── user_service.py            # UserServiceImpl(UserBase)
│   │   ├── team_service.py            # TeamServiceImpl(TeamBase)
│   │   └── project_board_service.py   # ProjectBoardServiceImpl(ProjectBoardBase)
│   ├── storage/                       # Storage abstraction
│   │   ├── __init__.py
│   │   └── file_storage.py            # BaseStorageManager & FileStorageManager
│   └── utils/                         # Shared utilities
│       ├── __init__.py
│       ├── exceptions.py              # Domain exception hierarchy
│       └── validators.py              # Payload, type, and length validators
├── tests/                             # Automated test suite
│   ├── __init__.py
│   ├── test_storage.py                # 12 tests
│   ├── test_validators.py             # 13 tests
│   ├── test_users.py                  # 19 tests
│   ├── test_teams.py                  # 34 tests
│   ├── test_project_boards.py         # 33 tests
│   └── test_api_views.py              # 12 tests
├── manage.py                          # Django management runner
├── ProblemStatement.md                # Original problem specification
├── project_board_base.py              # Preserved base interface (untouched)
├── team_base.py                       # Preserved base interface (untouched)
├── user_base.py                       # Preserved base interface (untouched)
├── requirements.txt                   # Declared dependencies (Django==5.2.19)
└── README.md                          # Project documentation
```

---

## 6. Installation & Setup

### Prerequisites
- Python 3.12+
- Virtual environment tool (`venv`)

### Setup Instructions
1. Navigate into the project directory:
   ```bash
   cd factwise-python
   ```

2. Create a virtual environment if one does not already exist:
   - On Windows (PowerShell):
     ```powershell
     python -m venv .venv
     ```
   - On macOS/Linux:
     ```bash
     python3 -m venv .venv
     ```

3. Activate the virtual environment:
   - On Windows (PowerShell):
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - On macOS/Linux:
     ```bash
     source .venv/bin/activate
     ```

4. Install project dependencies:
   ```bash
   pip install -r requirements.txt
   ```

5. Verify Django system configuration:
   ```bash
   python manage.py check
   ```

---

## 7. Running the Application

To start the local development server:
```bash
python manage.py runserver 8000
```

The API endpoints will be accessible at `http://127.0.0.1:8000/api/`.

---

## 8. API Reference

All requests and responses use UTF-8 JSON payloads.

### User Management
| Operation | Method | Endpoint | Request Payload | Response |
|---|---|---|---|---|
| Create User | `POST` | `/api/users/create/` | `{"name": "alice", "display_name": "Alice M"}` | `{"id": "<user_id>"}` (201) |
| List Users | `GET` | `/api/users/` | None | `[{"name": "...", "display_name": "...", "creation_time": "..."}]` (200) |
| Describe User | `POST` | `/api/users/describe/` | `{"id": "<user_id>"}` | `{"name": "...", "description": "...", "creation_time": "..."}` (200) |
| Update User | `POST` | `/api/users/update/` | `{"id": "<user_id>", "user": {"name": "alice", "display_name": "Alice New"}}` | `{"status": "SUCCESS", "id": "<user_id>"}` (200) |
| Get User Teams | `POST` | `/api/users/teams/` | `{"id": "<user_id>"}` | `[{"name": "...", "description": "...", "creation_time": "..."}]` (200) |

### Team Management
| Operation | Method | Endpoint | Request Payload | Response |
|---|---|---|---|---|
| Create Team | `POST` | `/api/teams/create/` | `{"name": "Alpha", "description": "Core Team", "admin": "<user_id>"}` | `{"id": "<team_id>"}` (201) |
| List Teams | `GET` | `/api/teams/` | None | `[{"name": "...", "description": "...", "creation_time": "...", "admin": "..."}]` (200) |
| Describe Team | `POST` | `/api/teams/describe/` | `{"id": "<team_id>"}` | `{"name": "...", "description": "...", "creation_time": "...", "admin": "..."}` (200) |
| Update Team | `POST` | `/api/teams/update/` | `{"id": "<team_id>", "team": {"name": "Alpha 2", "description": "Updated", "admin": "<user_id>"}}` | `{"status": "SUCCESS", "id": "<team_id>"}` (200) |
| Add Users | `POST` | `/api/teams/add-users/` | `{"id": "<team_id>", "users": ["<user_id_1>", "<user_id_2>"]}` | `{"status": "SUCCESS", "id": "<team_id>"}` (200) |
| Remove Users | `POST` | `/api/teams/remove-users/` | `{"id": "<team_id>", "users": ["<user_id_1>"]}` | `{"status": "SUCCESS", "id": "<team_id>"}` (200) |
| List Team Users | `POST` | `/api/teams/users/` | `{"id": "<team_id>"}` | `[{"id": "...", "name": "...", "display_name": "..."}]` (200) |

### Project Board & Task Management
| Operation | Method | Endpoint | Request Payload | Response |
|---|---|---|---|---|
| Create Board | `POST` | `/api/boards/create/` | `{"name": "Sprint 1", "description": "Sprint Board", "team_id": "<team_id>"}` | `{"id": "<board_id>"}` (201) |
| Close Board | `POST` | `/api/boards/close/` | `{"id": "<board_id>"}` | `{"status": "SUCCESS", "id": "<board_id>"}` (200) |
| Add Task | `POST` | `/api/boards/tasks/add/` | `{"title": "Task 1", "description": "Desc", "user_id": "<user_id>", "board_id": "<board_id>"}` | `{"id": "<task_id>"}` (201) |
| Update Task Status | `POST` | `/api/boards/tasks/update-status/` | `{"id": "<task_id>", "status": "COMPLETE"}` | `{"status": "SUCCESS", "id": "<task_id>"}` (200) |
| List Open Boards | `POST` | `/api/boards/list/` | `{"id": "<team_id>"}` | `[{"id": "<board_id>", "name": "<board_name>"}]` (200) |
| Export Board | `POST` | `/api/boards/export/` | `{"id": "<board_id>"}` | `{"out_file": "board_<board_id>.txt"}` (200) |

---

## 9. Design Decisions & Documented Assumptions

1. **`describe_user` Description Field**:
   The `create_user` method documents `name` and `display_name`, while `describe_user` returns `name`, `description`, and `creation_time`. In accordance with standard profile mapping, `describe_user` sets `description` to the user's `display_name`.
2. **`add_task` Board Identifier**:
   The base class docstring for `add_task` contained copy-pasted placeholders and omitted `board_id`, but explicitly constrained task titles to be unique per board and required boards to be `OPEN`. The service requires `board_id` in the request payload to maintain correct relational integrity between boards and tasks.
3. **Team Membership & Capacity Limits**:
   The constraint "Cap the max users that can be added to 50" was enforced in two dimensions: a maximum of 50 user IDs allowed in a single request payload, and a total team membership cap of 50 users.
4. **Empty Board Closure**:
   Boards with 0 tasks have no incomplete tasks; closing an empty board is permitted.
5. **Mutation Return Schemas**:
   Where base class docstrings left the return schema unspecified (`:return:`), operations return a deterministic JSON confirmation string: `{"status": "SUCCESS", "id": "<resource_id>"}`.

---

## 10. Running Automated Tests

Run the complete test suite:
```bash
python manage.py test tests
```

To run individual test modules:
```bash
python manage.py test tests.test_storage
python manage.py test tests.test_validators
python manage.py test tests.test_users
python manage.py test tests.test_teams
python manage.py test tests.test_project_boards
python manage.py test tests.test_api_views
```

The five service and storage test modules (`test_storage`, `test_users`, `test_teams`, `test_project_boards`, `test_api_views`) all construct `FileStorageManager` instances pointed at `tempfile.TemporaryDirectory()` paths and clean up after each test. The `test_validators` module tests pure validation functions that perform no file I/O. No test reads from or writes to the production `db/` or `out/` directories.

---

## 11. Submission Packaging

The following guidelines apply when creating a submission archive for assessment.

### Include
- All application source files (`planner_api/`, `planner_project/`, `tests/`)
- Original company-provided base classes (`user_base.py`, `team_base.py`, `project_board_base.py`)
- `manage.py`
- `README.md`
- `requirements.txt`
- `ProblemStatement.md` (if required as part of the assessment materials)

### Exclude
- Runtime database JSON files (`db/users.json`, `db/teams.json`, `db/boards.json`, `db/tasks.json`)
- Board export files (`out/*.txt`)
- Virtual environment directory (`.venv/`)
- Version control directory (`.git/`)
- Python bytecode caches (`__pycache__/`, `*.pyc`)
- Installed third-party libraries
- Temporary verification artifacts

The application initializes all required JSON storage files (`users.json`, `teams.json`, `boards.json`, `tasks.json`) automatically on first run via `FileStorageManager.init_storage()`. No manual database setup is required before starting the server or running the test suite.
