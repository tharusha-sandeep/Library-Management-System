# LibraHub – Library Management System

**LibraHub** is a full-stack Library Management System built with **Python**, **Flask**, **SQLite**, **Object-Oriented Programming**, and a responsive **Glassmorphism UI**. Designed with a layered repository architecture and hardened authentication/authorization, it manages books, members, borrowing and return workflows, overdue tracking, analytics reports, and system user administration.

---

## Key Features

- **Glassmorphism Responsive UI**: Unified frosted-glass design system using CSS custom properties, soft blue/cyan/purple mesh gradients, collapsible mobile drawer navigation, accessible confirmation modals, and password visibility toggles.
- **Authentication & Role-Based Access Control (RBAC)**:
  - Session-based login (`/login`) and `POST`-only logout (`/logout`).
  - Role permissions separating **Admin** (`admin`: full access including Reports, User Management, and catalog/member deletions) and **Staff** (`staff`: daily catalog, member, borrowing, returning, and history operations).
  - Secure CLI account management (`create-admin` and `reset-admin-password`).
- **User Management (`/users`, Admin Only)**:
  - Create, search, edit usernames/roles/passwords, activate/deactivate, and safely delete accounts.
  - Enforces self-protection (cannot delete, deactivate, or demote yourself) and transactional last-active-admin protection.
  - Immediately rejects deactivated users at login and invalidates active sessions on the next request.
- **Dashboard & Overdue Monitoring (`/`)**:
  - Live SQLite metrics: Total Books, Total Members, Currently Borrowed, Available Books, Overdue Books, and Total Borrowing Transactions.
  - Interactive Chart.js **Borrowing Activity Chart**, Overdue Books table with calculated overdue days, Recent Borrowing Activity, Top 5 Most Borrowed Books, Quick Actions, and Library Overview progress bars.
- **Book & Member Management (`/books`, `/members`)**:
  - Complete CRUD workflows with required-field validation, duplicate ISBN/email protection, search filtering, live active/total borrowing counts per member, and SQLite foreign-key preservation preventing deletion of members or books with borrowing history.
- **Borrowing, Returning & History (`/borrow`, `/return`, `/borrowing-history`)**:
  - Transactional borrowing (`BEGIN IMMEDIATE`) preventing concurrent double-borrowing, automatic 14-day due date calculation, return confirmation dialogs, duplicate-return guards, and searchable preserved history (`Borrowed`, `Returned`, `Overdue`).
- **Reports & Visual Analytics (`/reports`, Admin Only)**:
  - Interactive **Chart.js** visualizations (Monthly Borrowing Activity, Borrowing Status Distribution, Most Borrowed Books) with offline HTML summary fallbacks and validated `start_date`/`end_date` filtering.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3, Flask `3.1.3`, Flask-WTF `1.3.0`, WTForms `3.3.2`, Werkzeug `3.1.9`, Click `8.5.1` |
| **Database** | SQLite (`sqlite3` with `PRAGMA foreign_keys = ON` and parameterized queries) |
| **Frontend** | HTML5, Jinja2 `3.1.6`, CSS3 (Glassmorphism / Responsive Grid & Flexbox), Vanilla JavaScript |
| **Charts** | Chart.js `4.4.7` (CDN with graceful offline fallback) |

---

## Screenshots

Key screens included in the application:

| Screen | Route | Highlights |
|---|---|---|
| **Login** | `/login` | Frosted auth card, CSRF token, Show/Hide password toggle |
| **Dashboard** | `/` | 6 live KPI cards, Overdue Books table, Recent Activity, Most Borrowed Books |
| **Books & Members** | `/books`, `/members` | Searchable glass tables, status badges, unified forms, modal delete prompts |
| **Borrow & Return** | `/borrow`, `/return` | Available-book selector, 14-day due date preview, return confirmation modal |
| **Borrowing History** | `/borrowing-history` | Full loan audit log with search and `Borrowed` / `Returned` / `Overdue` badges |
| **Reports** | `/reports` | Date-range filter, monthly & status Chart.js charts, top-books breakdown |
| **User Management** | `/users` | Admin-only user directory, role/status pills, activation toggle, safe deletion |

*(To attach screenshots to your portfolio repository, place PNG captures under `docs/screenshots/` and link them here.)*

---

## Project Structure

```text
Library-Management-System/
├── app.py                              # Flask app, auth/RBAC decorators, routes, and CLI commands
├── database.py                         # SQLite connection helper, schema setup, and idempotent migrations
├── requirements.txt                    # Pinned Python dependencies
├── models/                             # OOP domain models (abstraction, inheritance, encapsulation)
│   ├── __init__.py
│   ├── library_item.py                 # Abstract base class (LibraryItem)
│   ├── book.py                         # Book model inheriting LibraryItem
│   ├── reference_book.py               # ReferenceBook subclass overriding borrow()
│   ├── member.py                       # Member domain model
│   └── library.py                      # In-memory Library aggregate model
├── repositories/                       # Data-access layer using parameterized SQLite queries
│   ├── __init__.py
│   ├── book_repository.py              # Book CRUD & search
│   ├── member_repository.py            # Member CRUD & search
│   ├── borrowing_repository.py         # Transactional borrow/return, due dates, overdue & history search
│   ├── dashboard_repository.py         # Dashboard KPIs, overdue list, top books, monthly/filtered reports
│   └── user_repository.py              # User auth, Werkzeug hashing, CRUD & transactional admin guards
├── static/
│   ├── css/
│   │   └── style.css                   # Tokenized Glassmorphism design system & responsive breakpoints
│   └── js/
│       └── ui.js                       # Mobile navigation drawer, confirmation modal & password toggles
├── templates/
│   ├── _icons.html                       # Reusable inline SVG icon macro library
│   ├── base.html                         # Shared Glassmorphism layout shell & modal container
│   ├── login.html                      # Authentication page
│   ├── dashboard.html                  # Overview dashboard
│   ├── books.html                      # Book catalog & search
│   ├── book_form.html                  # Add / Edit book form
│   ├── members.html                    # Member directory & search
│   ├── member_form.html                # Add / Edit member form
│   ├── borrow_book.html                # Borrow book workflow
│   ├── return_book.html                # Active loans & return processing
│   ├── borrowing_history.html          # Full borrowing log & search
│   ├── reports.html                    # Analytics, Chart.js & date-filtered reports
│   ├── users.html                      # Admin user management directory
│   └── user_form.html                  # Add / Edit user form
├── test_oop.py                         # OOP abstraction, inheritance, and polymorphism checks
├── test_database.py                    # Schema initialization check
├── test_crud.py                        # Book & Member repository CRUD checks
├── test_borrowing.py                   # Borrowing & returning repository checks
├── test_step15.py                      # Borrow, Return & History web route tests (isolated temp DB)
├── test_step16.py                      # Dashboard & Reports web route tests (isolated temp DB)
├── test_step17.py                      # Auth, CSRF, RBAC & CLI tests (isolated temp DB)
└── test_step18.py                      # User Management, migration & UI shell tests (isolated temp DB)
```

---

## Installation & Virtual Environment Setup

### 1. Clone the Repository

```bash
git clone https://github.com/tharusha-sandeep/Library-Management-System.git
cd Library-Management-System
```

### 2. Create & Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Environment Configuration

Configure environment variables before running in production or when persistent sessions across server restarts are needed:

- `SECRET_KEY` (or `FLASK_SECRET_KEY`): Secret key used to sign session cookies and CSRF tokens. If omitted locally, `app.py` generates a per-process 256-bit random fallback via `secrets.token_hex(32)`.
- `SESSION_COOKIE_SECURE`: Optional (`true` when serving over HTTPS; defaults to `false` for local HTTP development).

**Windows (PowerShell):**

```powershell
$env:SECRET_KEY = "<replace-with-a-long-random-secret-key>"
# Optional for HTTPS deployments:
# $env:SESSION_COOKIE_SECURE = "true"
```

**macOS / Linux:**

```bash
export SECRET_KEY="<replace-with-a-long-random-secret-key>"
# export SESSION_COOKIE_SECURE="true"
```

---

## Admin Account Setup (Flask CLI)

The SQLite schema is initialized automatically on startup (`database.initialize_database()`), creating all tables idempotently without modifying existing records.

Create the first administrator account securely via Flask CLI (input is masked and hashed with Werkzeug):

```bash
flask --app app create-admin
```

Reset an existing administrator password if forgotten (validates minimum 8 characters, preserves all other data):

```bash
flask --app app reset-admin-password
```

*(If multiple admin accounts exist, pass `--username <admin_username>` or select when prompted.)*

---

## Running the Application

Start the Flask server:

```bash
flask --app app run
```

Or run directly:

```bash
python app.py
```

Then open `http://127.0.0.1:5000` in your browser, log in at `/login` using your admin credentials, and use the sidebar **Logout** button (`POST /logout`) to terminate your session cleanly.

---

## Security Highlights

- **Password Storage**: Salted password hashing via `werkzeug.security.generate_password_hash` and `check_password_hash`; hashes are never rendered in templates or session payloads.
- **CSRF Protection**: Global `Flask-WTF` `CSRFProtect` enforced across all `POST` forms (authentication, logout, CRUD, borrowing, returning, and user administration).
- **Session Hardening**: `HttpOnly` and `SameSite=Lax` cookies, 8-hour lifetime, session regeneration (`session.clear()`) on login/logout, and per-request validation clearing sessions of deleted or deactivated users.
- **Open-Redirect & Enumeration Prevention**: Redirect `next` targets are validated against the application's host and scheme; invalid username and wrong password attempts return identical generic errors.
- **SQL Injection Defense**: All repository queries bind parameters via SQLite `?` placeholders and explicit column/role allowlists.
- **Admin Safeguards**: Backend `@role_required("admin")` guards all sensitive endpoints; `UserRepository` executes `BEGIN IMMEDIATE` checks preventing self-deletion, self-deactivation, self-demotion, or removal/deactivation of the last active administrator.

---

## Running Tests

The web and security test suites (`test_step15.py` – `test_step18.py`) run against isolated temporary SQLite databases via `tempfile.TemporaryDirectory()` so your local `library.db` is never altered:

```bash
python test_oop.py
python test_step15.py
python test_step16.py
python test_step17.py
python test_step18.py
```

*(Note: `test_database.py`, `test_crud.py`, and `test_borrowing.py` target `database.DATABASE_PATH` directly when run standalone.)*
