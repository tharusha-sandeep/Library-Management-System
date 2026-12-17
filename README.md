# LibraHub - Library Management System

A Library Management System built using Python, Flask, Object-Oriented Programming, and SQLite.

## Technologies

- Python
- Flask
- Flask-WTF (CSRF protection & form validation)
- Werkzeug (secure password hashing)
- HTML / Jinja2
- CSS
- JavaScript (Chart.js for Reports, with offline fallback)
- SQLite

## Features

- Glassmorphism Responsive UI (Frosted glass cards, gradient accents, mobile drawer, confirmation modals)
- Authentication & Session Security (Login, POST Logout, CSRF Protection, Role-Based Access)
- User Management (Admin CRUD, Role Assignment, Account Activation/Deactivation, Last-Admin Protection)
- Admin Dashboard & Overdue Monitoring
- Book Management (CRUD & Search)
- Member Management (CRUD & Search)
- Borrow & Return Management
- Borrowing History & Search
- Library Reports & Date Filtering

## Setup

1. Activate your virtual environment and install dependencies:

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Configure required environment variables before running in production or persistent sessions:

- `SECRET_KEY` (required for persistent signed Flask sessions across restarts; if omitted locally, an ephemeral random per-process key is generated at startup):

```powershell
$env:SECRET_KEY = "<replace-with-a-long-random-secret-key>"
```

- `SESSION_COOKIE_SECURE` (optional; set to `true` when serving over HTTPS):

```powershell
$env:SESSION_COOKIE_SECURE = "true"
```

## Creating the First Admin Account

Before logging in for the first time, create an administrator account securely using the Flask CLI command (passwords are masked and hashed using Werkzeug before storage):

```powershell
flask --app app create-admin
```

You will be prompted to enter an admin username and confirm a password (minimum 8 characters).

## Resetting an Admin Password

If you forget an admin password, reset it securely without modifying other database records:

```powershell
flask --app app reset-admin-password
```

You will be prompted to enter and confirm a new password (minimum 8 characters). If multiple admin accounts exist, pass `--username <name>` or enter the username when prompted.

## Running the Application

Start the Flask server:

```powershell
flask --app app run
```

Or run directly:

```powershell
python app.py
```

## Logging In

1. Open `http://127.0.0.1:5000` in your browser.
2. Unauthenticated requests are redirected to `/login`.
3. Sign in with the admin username and password you created via `flask --app app create-admin`.
4. Use the **Logout** button in the sidebar (`POST /logout`) to clear your session when finished.
