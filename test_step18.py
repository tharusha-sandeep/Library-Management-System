import os
import re
import sqlite3
import tempfile
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "step18-isolated-test-secret-key")

import database

_TEMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB_PATH = Path(_TEMP_DIR.name) / "test_step18.db"
database.DATABASE_PATH = _TEST_DB_PATH

import app as flask_app
from models.book import Book
from models.member import Member
from repositories.book_repository import BookRepository
from repositories.borrowing_repository import BorrowingRepository
from repositories.member_repository import MemberRepository
from repositories.user_repository import UserRepository


def _extract_csrf_token(html):
    match = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"',
        html
    )
    assert match is not None, "CSRF token input not found in HTML"
    return match.group(1)


def _login(client, username, password):
    login_html = client.get("/login").get_data(as_text=True)
    csrf_token = _extract_csrf_token(login_html)
    resp = client.post(
        "/login",
        data={
            "username": username,
            "password": password,
            "csrf_token": csrf_token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    post_token = _extract_csrf_token(html)
    return resp, post_token


def run_tests():
    flask_app.app.config["TESTING"] = True

    # 1. Test idempotent is_active migration on pre-Step-18 users schema
    mig_db = Path(_TEMP_DIR.name) / "pre_step18_mig.db"
    conn = sqlite3.connect(mig_db)
    try:
        conn.executescript("""
            CREATE TABLE books (
                book_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT UNIQUE NOT NULL,
                item_type TEXT NOT NULL DEFAULT 'book',
                is_available INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1))
            );
            CREATE TABLE members (
                member_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL
            );
            CREATE TABLE borrowings (
                borrowing_id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                book_id INTEGER NOT NULL,
                borrow_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                return_date TEXT
            );
            CREATE TABLE users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO books (title, author, isbn) VALUES ('Legacy Book', 'Author', 'ISBN-MIG-1');
            INSERT INTO members (name, email) VALUES ('Legacy Member', 'legacy@example.com');
            INSERT INTO borrowings (member_id, book_id) VALUES (1, 1);
            INSERT INTO users (username, password_hash, role) VALUES ('legacyadmin', 'hash', 'admin');
        """)
        conn.commit()
    finally:
        conn.close()

    orig_path = database.DATABASE_PATH
    database.DATABASE_PATH = mig_db
    try:
        database.initialize_database()
        database.initialize_database()  # Verify idempotency
        c = database.get_connection()
        try:
            cols = {r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()}
            assert "is_active" in cols
            legacy_user = dict(c.execute("SELECT * FROM users WHERE username = 'legacyadmin'").fetchone())
            assert legacy_user["is_active"] == 1
            assert c.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM borrowings").fetchone()[0] == 1
        finally:
            c.close()
    finally:
        database.DATABASE_PATH = orig_path
    print("[PASS] 1. Idempotent is_active migration preserves existing users and library data")

    # Seed primary admin & sample library data in isolated test_step18.db
    admin1_id = UserRepository.create_user("admin1", "AdminPass123!", role="admin", is_active=1)
    book_id = BookRepository.add_book(Book(None, "Glass UI Guide", "Jane Doe", "ISBN-S18-001"))
    member_id = MemberRepository.add_member(Member(None, "Kavi Perera", "kavi@example.com"))
    assert BorrowingRepository.borrow_book(member_id, book_id)["success"] is True

    client = flask_app.app.test_client()

    # 2. Unauthenticated access to all /users routes is blocked
    for path in ("/users", "/users/add", f"/users/edit/{admin1_id}"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.headers.get("Location", "")

    login_csrf = _extract_csrf_token(client.get("/login").get_data(as_text=True))
    for path in ("/users/add", f"/users/edit/{admin1_id}", f"/users/toggle-status/{admin1_id}", f"/users/delete/{admin1_id}"):
        resp = client.post(path, data={"csrf_token": login_csrf}, follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.headers.get("Location", "")
    print("[PASS] 2. Unauthenticated requests to all User Management routes redirect to /login")

    # Log in as admin1
    _, admin_csrf = _login(client, "admin1", "AdminPass123!")

    # 3. Last-active-admin protection when only 1 active admin exists
    r_self_del = client.post(
        f"/users/delete/{admin1_id}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert "You cannot delete your own account." in r_self_del.get_data(as_text=True)

    r_self_deact = client.post(
        f"/users/toggle-status/{admin1_id}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert "You cannot deactivate your own account." in r_self_deact.get_data(as_text=True)

    r_self_demote = client.post(
        f"/users/edit/{admin1_id}",
        data={
            "username": "admin1",
            "role": "staff",
            "is_active": "1",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "You cannot demote your own administrator role." in r_self_demote.get_data(as_text=True)
    assert UserRepository.get_user_by_id(admin1_id)["role"] == "admin"
    assert UserRepository.get_user_by_id(admin1_id)["is_active"] == 1
    print("[PASS] 3. Self-deletion, self-deactivation, and self-demotion rejected")

    # Direct repository transactional check on last active admin (without acting_user_id bypass)
    repo_deact = UserRepository.set_user_active_status(admin1_id, 0)
    assert repo_deact["success"] is False and "last active administrator" in repo_deact["message"]
    repo_demote = UserRepository.update_user(admin1_id, "admin1", "staff", 1)
    assert repo_demote["success"] is False and "last active administrator" in repo_demote["message"]
    repo_del = UserRepository.delete_user(admin1_id)
    assert repo_del["success"] is False and "last active administrator" in repo_del["message"]
    print("[PASS] 4. Last-active-admin protection enforced transactionally in UserRepository")

    # 5. CSRF validation on all state-changing /users POST endpoints
    for path in ("/users/add", f"/users/edit/{admin1_id}", f"/users/toggle-status/{admin1_id}", f"/users/delete/{admin1_id}"):
        csrf_fail = client.post(path, data={"username": "x"}, follow_redirects=False)
        assert csrf_fail.status_code == 400, f"Expected 400 CSRF failure for {path}"
    print("[PASS] 5. CSRF protection enforced on all User Management POST endpoints")

    # 6. User creation validation + invalid role/state + duplicate username
    bad_role = client.post(
        "/users/add",
        data={
            "username": "staff1",
            "role": "superuser",
            "is_active": "1",
            "password": "StaffPass123!",
            "confirm_password": "StaffPass123!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "Invalid role" in bad_role.get_data(as_text=True)

    bad_status = client.post(
        "/users/add",
        data={
            "username": "staff1",
            "role": "staff",
            "is_active": "99",
            "password": "StaffPass123!",
            "confirm_password": "StaffPass123!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "Invalid account status" in bad_status.get_data(as_text=True)

    short_pw = client.post(
        "/users/add",
        data={
            "username": "staff1",
            "role": "staff",
            "is_active": "1",
            "password": "short",
            "confirm_password": "short",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "at least 8 characters" in short_pw.get_data(as_text=True)

    mismatch_pw = client.post(
        "/users/add",
        data={
            "username": "staff1",
            "role": "staff",
            "is_active": "1",
            "password": "StaffPass123!",
            "confirm_password": "OtherPass123!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "Passwords do not match." in mismatch_pw.get_data(as_text=True)

    dup_user = client.post(
        "/users/add",
        data={
            "username": "admin1",
            "role": "staff",
            "is_active": "1",
            "password": "StaffPass123!",
            "confirm_password": "StaffPass123!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "This username already exists." in dup_user.get_data(as_text=True)
    print("[PASS] 6. Invalid role, invalid state, weak/mismatched password, and duplicate username rejected")

    # 7. Create staff user and second admin user via UI route
    create_staff = client.post(
        "/users/add",
        data={
            "username": "staff1",
            "role": "staff",
            "is_active": "1",
            "password": "StaffPass123!",
            "confirm_password": "StaffPass123!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "User &#39;staff1&#39; created successfully!" in create_staff.get_data(as_text=True) or "created successfully" in create_staff.get_data(as_text=True)

    create_admin2 = client.post(
        "/users/add",
        data={
            "username": "admin2",
            "role": "admin",
            "is_active": "1",
            "password": "AdminTwo123!",
            "confirm_password": "AdminTwo123!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "admin2" in create_admin2.get_data(as_text=True)

    staff1 = UserRepository.get_user_by_username("staff1")
    admin2 = UserRepository.get_user_by_username("admin2")
    assert staff1 is not None and staff1["role"] == "staff" and staff1["is_active"] == 1
    assert staff1["password_hash"] != "StaffPass123!"
    assert UserRepository.count_active_admins() == 2

    # Ensure password hashes are never exposed in /users or /users/edit
    users_html = client.get("/users").get_data(as_text=True)
    assert staff1["password_hash"] not in users_html
    assert admin2["password_hash"] not in users_html
    edit_html = client.get(f"/users/edit/{staff1['user_id']}").get_data(as_text=True)
    assert staff1["password_hash"] not in edit_html
    assert "StaffPass123!" not in edit_html
    print("[PASS] 7. Users created securely with Werkzeug hashing and no hash exposure")

    # 8. Search users works
    search_html = client.get("/users?q=staff").get_data(as_text=True)
    assert "staff1" in search_html
    assert "admin2" not in search_html
    print("[PASS] 8. User search filters by username/role")

    # 9. Staff authorization: staff1 can log in and access standard routes, denied (403) on /users* & /reports
    staff_client = flask_app.app.test_client()
    staff_login_resp, staff_csrf = _login(staff_client, "staff1", "StaffPass123!")
    staff_dash_html = staff_login_resp.get_data(as_text=True)
    assert 'href="/users"' not in staff_dash_html
    assert 'href="/reports"' not in staff_dash_html
    assert staff_client.get("/books").status_code == 200
    assert staff_client.get("/members").status_code == 200
    assert staff_client.get("/borrow").status_code == 200
    assert staff_client.get("/return").status_code == 200
    assert staff_client.get("/borrowing-history").status_code == 200

    for admin_only_get in ("/users", "/users/add", f"/users/edit/{admin1_id}", "/reports"):
        assert staff_client.get(admin_only_get).status_code == 403
    for admin_only_post in (
        "/users/add",
        f"/users/edit/{admin1_id}",
        f"/users/toggle-status/{admin1_id}",
        f"/users/delete/{admin1_id}",
    ):
        assert staff_client.post(admin_only_post, data={"csrf_token": staff_csrf}).status_code == 403
    print("[PASS] 9. Admin authorization enforced on backend and admin nav hidden from staff")

    # 10. Active session invalidation when admin deactivates logged-in staff1
    assert client.get(f"/users/toggle-status/{staff1['user_id']}").status_code == 405
    deact_resp = client.post(
        f"/users/toggle-status/{staff1['user_id']}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert "deactivated successfully" in deact_resp.get_data(as_text=True)
    assert UserRepository.get_user_by_id(staff1["user_id"])["is_active"] == 0

    # staff_client's next request loses access immediately and redirects to /login
    kicked = staff_client.get("/books", follow_redirects=False)
    assert kicked.status_code == 302
    assert "/login" in kicked.headers.get("Location", "")

    # Inactive user cannot log in (correct password -> deactivated msg; wrong password -> generic msg)
    s_login_csrf = _extract_csrf_token(staff_client.get("/login").get_data(as_text=True))
    inactive_good_pw = staff_client.post(
        "/login",
        data={"username": "staff1", "password": "StaffPass123!", "csrf_token": s_login_csrf},
        follow_redirects=True,
    )
    assert "This account has been deactivated." in inactive_good_pw.get_data(as_text=True)
    assert UserRepository.verify_user_credentials("staff1", "StaffPass123!") is None

    s_login_csrf2 = _extract_csrf_token(inactive_good_pw.get_data(as_text=True))
    inactive_bad_pw = staff_client.post(
        "/login",
        data={"username": "staff1", "password": "WrongPassword!", "csrf_token": s_login_csrf2},
        follow_redirects=True,
    )
    assert "Invalid username or password." in inactive_bad_pw.get_data(as_text=True)
    print("[PASS] 10. Deactivated user blocked from login and active session invalidated immediately")

    # 11. Reactivate user, edit username/role/password, and verify new credentials
    react_resp = client.post(
        f"/users/toggle-status/{staff1['user_id']}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert "activated successfully" in react_resp.get_data(as_text=True)

    # Edit username & role without changing password
    edit_resp = client.post(
        f"/users/edit/{staff1['user_id']}",
        data={
            "username": "staff1_renamed",
            "role": "admin",
            "is_active": "1",
            "password": "",
            "confirm_password": "",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "User updated successfully." in edit_resp.get_data(as_text=True)
    updated_staff = UserRepository.get_user_by_id(staff1["user_id"])
    assert updated_staff["username"] == "staff1_renamed"
    assert updated_staff["role"] == "admin"
    assert UserRepository.verify_user_credentials("staff1_renamed", "StaffPass123!") is not None

    # Edit with new password and demote back to staff
    edit_pw_resp = client.post(
        f"/users/edit/{staff1['user_id']}",
        data={
            "username": "staff1_renamed",
            "role": "staff",
            "is_active": "1",
            "password": "UpdatedStaff999!",
            "confirm_password": "UpdatedStaff999!",
            "csrf_token": admin_csrf,
        },
        follow_redirects=True,
    )
    assert "User updated successfully." in edit_pw_resp.get_data(as_text=True)
    assert UserRepository.verify_user_credentials("staff1_renamed", "StaffPass123!") is None
    assert UserRepository.verify_user_credentials("staff1_renamed", "UpdatedStaff999!") is not None
    print("[PASS] 11. User activation, username edit, role update, and optional password update work")

    # 12. Last active admin protection when admin2 is deactivated -> admin1 cannot be deactivated/demoted/deleted
    client.post(
        f"/users/toggle-status/{admin2['user_id']}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert UserRepository.count_active_admins() == 1
    assert UserRepository.set_user_active_status(admin1_id, 0)["success"] is False
    assert UserRepository.delete_user(admin1_id)["success"] is False

    # 13. Safe user deletion (GET returns 405; POST deletes non-last user and invalidates their session)
    _login(staff_client, "staff1_renamed", "UpdatedStaff999!")
    assert client.get(f"/users/delete/{staff1['user_id']}").status_code == 405
    del_resp = client.post(
        f"/users/delete/{staff1['user_id']}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert "deleted successfully" in del_resp.get_data(as_text=True)
    assert UserRepository.get_user_by_id(staff1["user_id"]) is None
    assert staff_client.get("/", follow_redirects=False).status_code == 302

    # Also clean up inactive admin2
    del_a2 = client.post(
        f"/users/delete/{admin2['user_id']}",
        data={"csrf_token": admin_csrf},
        follow_redirects=True,
    )
    assert "deleted successfully" in del_a2.get_data(as_text=True)
    print("[PASS] 12 & 13. Safe deletion and deleted-user session invalidation verified")

    # 14. Glassmorphism UI consistency & static assets check across all 13 pages
    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/ui.js").status_code == 200
    css_text = Path(flask_app.app.root_path, "static", "css", "style.css").read_text(encoding="utf-8")
    assert "backdrop-filter" in css_text and "--glass-bg" in css_text

    authenticated_pages = [
        "/",
        "/books",
        "/books/add",
        f"/books/edit/{book_id}",
        "/members",
        "/members/add",
        f"/members/edit/{member_id}",
        "/borrow",
        "/return",
        "/borrowing-history",
        "/reports",
        "/users",
        "/users/add",
        f"/users/edit/{admin1_id}",
    ]
    for path in authenticated_pages:
        page_resp = client.get(path)
        assert page_resp.status_code == 200, f"{path} returned {page_resp.status_code}"
        page_html = page_resp.get_data(as_text=True)
        assert 'id="appSidebar"' in page_html
        assert 'id="confirmModal"' in page_html
        assert "/static/js/ui.js" in page_html
        assert "/static/css/style.css" in page_html

    # Existing library borrowing data preserved intact
    assert BookRepository.get_book_by_id(book_id)["is_available"] == 0
    assert len(BorrowingRepository.get_borrowing_history()) == 1
    print("[PASS] 14. Glassmorphism shell, modal, JS, CSS, and library integrity verified across all pages")

    print("\nALL STEP 18 TESTS PASSED!")


if __name__ == "__main__":
    try:
        run_tests()
    finally:
        _TEMP_DIR.cleanup()
