import os
import re
import sqlite3
import tempfile
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "step17-isolated-test-secret-key")

import database

_TEMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB_PATH = Path(_TEMP_DIR.name) / "test_step17.db"
database.DATABASE_PATH = _TEST_DB_PATH

import app as flask_app
from models.book import Book
from models.member import Member
from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository
from repositories.user_repository import UserRepository


def _extract_csrf_token(html):
    match = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"',
        html
    )
    assert match is not None, "CSRF token input not found in HTML"
    return match.group(1)


def run_tests():
    flask_app.app.config["TESTING"] = True
    client = flask_app.app.test_client()

    # 1. Users table creation
    conn = database.get_connection()
    try:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "users" in tables
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        assert {"user_id", "username", "password_hash", "role", "created_at"}.issubset(columns)
    finally:
        conn.close()
    print("[PASS] 1. Users table created with expected columns")

    # 2. Admin user creation (via Flask CLI command and repository)
    cli_runner = flask_app.app.test_cli_runner()

    # Reset fails cleanly when no admin exists
    no_admin_res = cli_runner.invoke(args=["reset-admin-password"])
    assert no_admin_res.exit_code != 0
    assert "No admin account found" in no_admin_res.output

    cli_result = cli_runner.invoke(
        args=["create-admin"],
        input="libadmin\nAdminPass123!\nAdminPass123!\n",
    )
    assert cli_result.exit_code == 0, cli_result.output
    assert "created successfully" in cli_result.output
    assert "AdminPass123!" not in cli_result.output
    print("[PASS] 2. Admin user created via `flask create-admin` without exposing password")

    # 3. Password hashing & no plaintext storage
    stored = UserRepository.get_user_by_username("libadmin")
    assert stored is not None
    assert stored["role"] == "admin"
    assert stored["password_hash"] != "AdminPass123!"
    assert "AdminPass123!" not in stored["password_hash"]
    verified = UserRepository.verify_user_credentials("libadmin", "AdminPass123!")
    assert verified is not None and "password_hash" not in verified
    print("[PASS] 3. Password hashed with Werkzeug and hash excluded from verified user object")

    # 14. Duplicate username handling (repository & CLI)
    dup_error_raised = False
    try:
        UserRepository.create_user("libadmin", "AnotherPass123!")
    except sqlite3.IntegrityError:
        dup_error_raised = True
    assert dup_error_raised is True

    dup_cli_result = cli_runner.invoke(
        args=["create-admin"],
        input="libadmin\n",
    )
    assert dup_cli_result.exit_code != 0
    assert "already exists" in dup_cli_result.output
    print("[PASS] 14. Duplicate username rejected by repository and CLI")

    # 8–12. Route protection when unauthenticated (+ static CSS accessible)
    assert client.get("/static/css/style.css").status_code == 200

    protected_gets = [
        "/",
        "/books",
        "/books/add",
        "/members",
        "/members/add",
        "/borrow",
        "/return",
        "/borrowing-history",
        "/reports",
    ]
    for path in protected_gets:
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302, f"{path} returned {resp.status_code}"
        assert "/login" in resp.headers.get("Location", "")

    # Protected POST routes without session also fail/redirect (with valid CSRF token)
    login_html = client.get("/login").get_data(as_text=True)
    csrf_token = _extract_csrf_token(login_html)
    for path in ("/books/add", "/members/add", "/borrow", "/return/1", "/logout"):
        resp = client.post(
            path,
            data={"csrf_token": csrf_token},
            follow_redirects=False,
        )
        assert resp.status_code == 302, f"POST {path} returned {resp.status_code}"
        assert "/login" in resp.headers.get("Location", "")
    print("[PASS] 8-12. All protected routes redirect unauthenticated users to /login while static files stay accessible")

    # CSRF protection verification on login
    bad_csrf_resp = client.post(
        "/login",
        data={"username": "libadmin", "password": "AdminPass123!"},
        follow_redirects=False,
    )
    assert bad_csrf_resp.status_code == 400
    print("[PASS] Extra: Missing CSRF token on login is rejected (400)")

    # 5. Incorrect password rejection
    login_html = client.get("/login").get_data(as_text=True)
    csrf_token = _extract_csrf_token(login_html)
    wrong_pw_resp = client.post(
        "/login",
        data={
            "username": "libadmin",
            "password": "WrongPassword!",
            "csrf_token": csrf_token,
        },
        follow_redirects=True,
    )
    assert wrong_pw_resp.status_code == 200
    wrong_pw_html = wrong_pw_resp.get_data(as_text=True)
    assert "Invalid username or password." in wrong_pw_html
    assert client.get("/", follow_redirects=False).status_code == 302
    print("[PASS] 5. Incorrect password rejected cleanly without creating session")

    # 6. Unknown username rejection (generic error message, no enumeration)
    unknown_resp = client.post(
        "/login",
        data={
            "username": "unknown_user",
            "password": "SomePassword123!",
            "csrf_token": csrf_token,
        },
        follow_redirects=True,
    )
    assert unknown_resp.status_code == 200
    assert "Invalid username or password." in unknown_resp.get_data(as_text=True)
    assert client.get("/", follow_redirects=False).status_code == 302
    print("[PASS] 6. Unknown username rejected with non-enumerating error message")

    # Open redirect protection on login
    evil_login_resp = client.post(
        "/login",
        data={
            "username": "libadmin",
            "password": "AdminPass123!",
            "next": "https://evil.example.com/phish",
            "csrf_token": csrf_token,
        },
        follow_redirects=False,
    )
    assert evil_login_resp.status_code == 302
    assert "evil.example.com" not in evil_login_resp.headers.get("Location", "")

    # Log out to test clean login redirect to dashboard and safe local next
    post_evil_dash = client.get("/").get_data(as_text=True)
    logout_token = _extract_csrf_token(post_evil_dash)
    client.post("/logout", data={"csrf_token": logout_token}, follow_redirects=True)

    # 4 & 13. Correct login & authenticated access to protected routes
    login_html = client.get("/login").get_data(as_text=True)
    csrf_token = _extract_csrf_token(login_html)
    ok_login = client.post(
        "/login",
        data={
            "username": "libadmin",
            "password": "AdminPass123!",
            "csrf_token": csrf_token,
        },
        follow_redirects=True,
    )
    assert ok_login.status_code == 200
    ok_html = ok_login.get_data(as_text=True)
    assert "Welcome back, libadmin!" in ok_html
    assert "libadmin" in ok_html
    assert stored["password_hash"] not in ok_html

    # Authenticated user visiting /login is redirected to dashboard
    login_redirect = client.get("/login", follow_redirects=False)
    assert login_redirect.status_code == 302
    assert login_redirect.headers.get("Location", "").endswith("/")

    for path in protected_gets:
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 200, f"Authenticated {path} returned {resp.status_code}"
        page_html = resp.get_data(as_text=True)
        assert 'action="/logout"' in page_html
        assert stored["password_hash"] not in page_html
    print("[PASS] 4 & 13. Valid login grants access to all protected routes and hides password hashes")

    # Role authorization check (non-admin role denied admin-only routes with 403)
    UserRepository.create_user("staffuser", "StaffPass123!", role="staff")
    staff_client = flask_app.app.test_client()
    staff_csrf = _extract_csrf_token(staff_client.get("/login").get_data(as_text=True))
    staff_client.post(
        "/login",
        data={"username": "staffuser", "password": "StaffPass123!", "csrf_token": staff_csrf},
        follow_redirects=True,
    )
    staff_dash = staff_client.get("/")
    assert staff_dash.status_code == 200
    staff_post_csrf = _extract_csrf_token(staff_dash.get_data(as_text=True))
    assert staff_client.get("/reports").status_code == 403
    book_id = BookRepository.add_book(Book(None, "Auth Test Book", "Author", "ISBN-AUTH-01"))
    assert staff_client.post(
        f"/books/delete/{book_id}",
        data={"csrf_token": staff_post_csrf},
    ).status_code == 403
    print("[PASS] Extra: Role-based authorization enforces 403 on admin-only routes for non-admin user")

    # 7 & 15. Logout requires POST, clears session, and blocks protected routes afterwards
    assert client.get("/logout").status_code == 405

    dash_html = client.get("/").get_data(as_text=True)
    logout_csrf = _extract_csrf_token(dash_html)
    logout_resp = client.post(
        "/logout",
        data={"csrf_token": logout_csrf},
        follow_redirects=True,
    )
    assert logout_resp.status_code == 200
    assert "You have been logged out successfully." in logout_resp.get_data(as_text=True)

    with client.session_transaction() as sess:
        assert "user_id" not in sess

    for path in ("/", "/books", "/members", "/borrow", "/reports"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.headers.get("Location", "")
    print("[PASS] 7 & 15. POST logout clears session and restores route protection")

    # Reset admin password tests (isolated temporary DB)
    member_id = MemberRepository.add_member(
        Member(None, "Reset Test Member", "resetmember@example.com")
    )
    before_admin = UserRepository.get_user_by_username("libadmin")
    before_staff = UserRepository.get_user_by_username("staffuser")
    conn = database.get_connection()
    try:
        user_count_before = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        book_count_before = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
        member_count_before = conn.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    finally:
        conn.close()

    # Short password (< 8 chars) rejected without changing hash
    short_res = cli_runner.invoke(
        args=["reset-admin-password"],
        input="short\nshort\n",
    )
    assert short_res.exit_code != 0
    assert "at least 8 characters" in short_res.output
    assert UserRepository.get_user_by_username("libadmin")["password_hash"] == before_admin["password_hash"]

    # Mismatched password confirmation rejected without changing hash
    mismatch_res = cli_runner.invoke(
        args=["reset-admin-password"],
        input="NewStrongPass123!\nDifferentPass123!\n",
    )
    assert mismatch_res.exit_code != 0
    assert UserRepository.get_user_by_username("libadmin")["password_hash"] == before_admin["password_hash"]

    # Non-admin user cannot be reset via reset-admin-password
    non_admin_res = cli_runner.invoke(
        args=["reset-admin-password", "--username", "staffuser"],
    )
    assert non_admin_res.exit_code != 0
    assert "not found" in non_admin_res.output

    # Valid reset for single admin (no --username needed)
    reset_res = cli_runner.invoke(
        args=["reset-admin-password"],
        input="ResetAdminPass456!\nResetAdminPass456!\n",
    )
    assert reset_res.exit_code == 0, reset_res.output
    assert "updated successfully" in reset_res.output
    assert "ResetAdminPass456!" not in reset_res.output

    after_admin = UserRepository.get_user_by_username("libadmin")
    assert after_admin["user_id"] == before_admin["user_id"]
    assert after_admin["password_hash"] != before_admin["password_hash"]
    assert after_admin["password_hash"] != "ResetAdminPass456!"
    assert UserRepository.get_user_by_username("staffuser")["password_hash"] == before_staff["password_hash"]

    conn = database.get_connection()
    try:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == user_count_before
        assert conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == book_count_before
        assert conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == member_count_before
    finally:
        conn.close()

    # Old password rejected and new password logs in cleanly
    login_csrf_after_reset = _extract_csrf_token(client.get("/login").get_data(as_text=True))
    old_pw_login = client.post(
        "/login",
        data={
            "username": "libadmin",
            "password": "AdminPass123!",
            "csrf_token": login_csrf_after_reset,
        },
        follow_redirects=True,
    )
    assert "Invalid username or password." in old_pw_login.get_data(as_text=True)

    login_csrf_new = _extract_csrf_token(old_pw_login.get_data(as_text=True))
    new_pw_login = client.post(
        "/login",
        data={
            "username": "libadmin",
            "password": "ResetAdminPass456!",
            "csrf_token": login_csrf_new,
        },
        follow_redirects=True,
    )
    assert new_pw_login.status_code == 200
    assert "Welcome back, libadmin!" in new_pw_login.get_data(as_text=True)

    # Multiple admins: prompts for username and leaves other admin intact
    UserRepository.create_user("secondadmin", "SecondInit123!", role="admin")
    multi_reset = cli_runner.invoke(
        args=["reset-admin-password"],
        input="secondadmin\nSecondNewPass789!\nSecondNewPass789!\n",
    )
    assert multi_reset.exit_code == 0, multi_reset.output
    assert UserRepository.verify_user_credentials("secondadmin", "SecondNewPass789!") is not None
    assert UserRepository.verify_user_credentials("libadmin", "ResetAdminPass456!") is not None
    assert BookRepository.get_book_by_id(book_id) is not None
    assert MemberRepository.get_member_by_id(member_id) is not None
    print("[PASS] Extra: reset-admin-password CLI validates, hashes, updates target admin only, and preserves all other records")

    print("\nALL STEP 17 TESTS PASSED!")


if __name__ == "__main__":
    try:
        run_tests()
    finally:
        _TEMP_DIR.cleanup()
