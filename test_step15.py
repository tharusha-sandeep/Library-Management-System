import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import database

_TEMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB_PATH = Path(_TEMP_DIR.name) / "test_step15.db"
database.DATABASE_PATH = _TEST_DB_PATH

import app as flask_app
from models.book import Book
from models.member import Member
from repositories.book_repository import BookRepository
from repositories.borrowing_repository import BorrowingRepository
from repositories.member_repository import MemberRepository
from repositories.user_repository import UserRepository


def _authenticate_test_client(client):
    UserRepository.create_user("step15admin", "Step15Pass123!", role="admin")
    login_html = client.get("/login").get_data(as_text=True)
    csrf_token = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"',
        login_html,
    ).group(1)
    resp = client.post(
        "/login",
        data={
            "username": "step15admin",
            "password": "Step15Pass123!",
            "csrf_token": csrf_token,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    post_login_token = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"',
        resp.get_data(as_text=True),
    ).group(1)

    orig_post = client.post

    def post_with_csrf(url, *args, **kwargs):
        data = dict(kwargs.pop("data", {}) or {})
        data.setdefault("csrf_token", post_login_token)
        return orig_post(url, *args, data=data, **kwargs)

    client.post = post_with_csrf


def run_tests():
    flask_app.app.config["TESTING"] = True
    client = flask_app.app.test_client()
    _authenticate_test_client(client)

    # Seed sample books and members
    book1_id = BookRepository.add_book(
        Book(None, "Clean Code", "Robert Martin", "ISBN-S15-001")
    )
    book2_id = BookRepository.add_book(
        Book(None, "Python Crash Course", "Eric Matthes", "ISBN-S15-002")
    )
    member1_id = MemberRepository.add_member(
        Member(None, "Kasun Perera", "kasun@example.com")
    )
    member2_id = MemberRepository.add_member(
        Member(None, "Nimali Silva", "nimali@example.com")
    )

    # 1. Borrowing page loads
    resp = client.get("/borrow")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Borrow a Book" in html
    assert "Clean Code" in html
    assert "Kasun Perera" in html
    expected_borrow_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    expected_due_date = (
        datetime.now(timezone.utc) + timedelta(days=14)
    ).strftime("%Y-%m-%d")
    assert expected_borrow_date in html
    assert expected_due_date in html
    print("[PASS] 1. Borrowing page loads with members, available books, and 14-day due date")

    # 2. Return page loads (empty state)
    resp = client.get("/return")
    assert resp.status_code == 200
    assert "No currently borrowed books." in resp.get_data(as_text=True)
    print("[PASS] 2. Return page loads")

    # 3. Borrowing history page loads (empty state)
    resp = client.get("/borrowing-history")
    assert resp.status_code == 200
    assert "No borrowing records found." in resp.get_data(as_text=True)
    print("[PASS] 3. Borrowing history page loads")

    # 4. A registered member can borrow an available book
    resp = client.post(
        "/borrow",
        data={"member_id": str(member1_id), "book_id": str(book1_id)},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Book borrowed successfully." in html
    assert BookRepository.get_book_by_id(book1_id)["is_available"] == 0
    print("[PASS] 4. Registered member can borrow an available book")

    # 5. An unavailable book cannot be borrowed again
    borrow_html = client.get("/borrow").get_data(as_text=True)
    book_select_section = borrow_html.split('id="book_id"')[1].split("</select>")[0]
    assert f'value="{book1_id}"' not in book_select_section
    assert "Clean Code" not in book_select_section
    assert "Python Crash Course" in book_select_section

    resp = client.post(
        "/borrow",
        data={"member_id": str(member2_id), "book_id": str(book1_id)},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Book is already borrowed." in resp.get_data(as_text=True)
    print("[PASS] 5. Unavailable book cannot be borrowed again")

    # 6. Invalid member IDs are rejected
    for bad_member in ("", "abc", "-1", "99999"):
        resp = client.post(
            "/borrow",
            data={"member_id": bad_member, "book_id": str(book2_id)},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        err_html = resp.get_data(as_text=True)
        assert any(
            msg in err_html
            for msg in (
                "Please select both a member and a book.",
                "Invalid member or book selection.",
                "Member not found.",
            )
        )
    assert BookRepository.get_book_by_id(book2_id)["is_available"] == 1
    print("[PASS] 6. Invalid member IDs are rejected")

    # 7. Invalid book IDs are rejected
    for bad_book in ("", "xyz", "-1", "99999"):
        resp = client.post(
            "/borrow",
            data={"member_id": str(member1_id), "book_id": bad_book},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        err_html = resp.get_data(as_text=True)
        assert any(
            msg in err_html
            for msg in (
                "Please select both a member and a book.",
                "Invalid member or book selection.",
                "Book not found.",
            )
        )
    print("[PASS] 7. Invalid book IDs are rejected")

    # Verify active borrowing displays properly on /return
    active = BorrowingRepository.get_active_borrowings()
    assert len(active) == 1
    borrowing_id = active[0]["borrowing_id"]

    return_html = client.get("/return").get_data(as_text=True)
    assert str(borrowing_id) in return_html
    assert "Clean Code" in return_html
    assert "Kasun Perera" in return_html
    assert expected_due_date in return_html
    assert "return confirm(" in return_html

    # 8. A borrowed book can be returned
    assert client.get(f"/return/{borrowing_id}").status_code == 405
    resp = client.post(f"/return/{borrowing_id}", follow_redirects=True)
    assert resp.status_code == 200
    assert "Book returned successfully." in resp.get_data(as_text=True)
    assert "No currently borrowed books." in resp.get_data(as_text=True)
    print("[PASS] 8. Borrowed book can be returned")

    # 9. A returned book cannot be returned again (and missing ID is handled)
    resp = client.post(f"/return/{borrowing_id}", follow_redirects=True)
    assert resp.status_code == 200
    assert "This book has already been returned." in resp.get_data(as_text=True)

    resp = client.post("/return/99999", follow_redirects=True)
    assert resp.status_code == 200
    assert "Borrowing record not found." in resp.get_data(as_text=True)
    print("[PASS] 9. Returned book cannot be returned again and missing ID handled")

    # 10. Borrowing history remains available after returning (and search works)
    history = BorrowingRepository.get_borrowing_history()
    assert len(history) == 1
    assert history[0]["status"] == "Returned"
    assert history[0]["return_date"] is not None

    history_html = client.get("/borrowing-history").get_data(as_text=True)
    assert "Clean Code" in history_html
    assert "Kasun Perera" in history_html
    assert "Returned" in history_html

    search_hit = client.get("/borrowing-history?q=Clean").get_data(as_text=True)
    assert "Clean Code" in search_hit
    search_miss = client.get("/borrowing-history?q=NoMatchXYZ").get_data(as_text=True)
    assert "No borrowing records found." in search_miss
    print("[PASS] 10. Borrowing history preserved after return and search works")

    # 11. Returned book becomes available again and can be borrowed again
    assert BookRepository.get_book_by_id(book1_id)["is_available"] == 1
    assert "Clean Code" in client.get("/borrow").get_data(as_text=True)
    resp = client.post(
        "/borrow",
        data={"member_id": str(member2_id), "book_id": str(book1_id)},
        follow_redirects=True,
    )
    assert "Book borrowed successfully." in resp.get_data(as_text=True)
    assert BookRepository.get_book_by_id(book1_id)["is_available"] == 0
    print("[PASS] 11. Returned book becomes available again")

    # 12. Overdue status is calculated correctly
    # Borrow book2 for member1, then test 14-day boundary vs 15-day overdue
    assert BorrowingRepository.borrow_book(member1_id, book2_id)["success"] is True
    active_list = BorrowingRepository.get_active_borrowings()
    book2_loan = next(b for b in active_list if b["book_id"] == book2_id)
    book1_loan = next(b for b in active_list if b["book_id"] == book1_id)

    now_utc = datetime.now(timezone.utc)
    conn = database.get_connection()
    try:
        # 14 days ago -> due today -> still "Borrowed" (not overdue)
        conn.execute(
            "UPDATE borrowings SET borrow_date = ? WHERE borrowing_id = ?",
            ((now_utc - timedelta(days=14)).strftime("%Y-%m-%d %H:%M:%S"), book1_loan["borrowing_id"]),
        )
        # 15 days ago -> due yesterday -> "Overdue"
        conn.execute(
            "UPDATE borrowings SET borrow_date = ? WHERE borrowing_id = ?",
            ((now_utc - timedelta(days=15)).strftime("%Y-%m-%d %H:%M:%S"), book2_loan["borrowing_id"]),
        )
        conn.commit()
    finally:
        conn.close()

    updated_history = BorrowingRepository.get_borrowing_history()
    h_book1 = next(h for h in updated_history if h["borrowing_id"] == book1_loan["borrowing_id"])
    h_book2 = next(h for h in updated_history if h["borrowing_id"] == book2_loan["borrowing_id"])
    assert h_book1["status"] == "Borrowed" and h_book1["is_overdue"] is False
    assert h_book2["status"] == "Overdue" and h_book2["is_overdue"] is True

    assert "Overdue" in client.get("/return").get_data(as_text=True)
    assert "Overdue" in client.get("/borrowing-history").get_data(as_text=True)

    # Returning the overdue book flips its status back to "Returned"
    client.post(f"/return/{book2_loan['borrowing_id']}", follow_redirects=True)
    post_return_history = BorrowingRepository.get_borrowing_history()
    h_book2_after = next(h for h in post_return_history if h["borrowing_id"] == book2_loan["borrowing_id"])
    assert h_book2_after["status"] == "Returned" and h_book2_after["is_overdue"] is False
    print("[PASS] 12. Overdue status calculates correctly for active vs returned borrowings")

    # 13. Dashboard still works and includes Quick Actions & navigation links
    dash_resp = client.get("/")
    assert dash_resp.status_code == 200
    dash_html = dash_resp.get_data(as_text=True)
    assert 'href="/books/add"' in dash_html
    assert 'href="/members/add"' in dash_html
    assert 'href="/borrow"' in dash_html
    assert 'href="/return"' in dash_html
    assert 'href="/borrowing-history"' in dash_html
    print("[PASS] 13. Dashboard works with updated Quick Actions and navigation")

    # 14. Book Management still works
    books_resp = client.get("/books")
    assert books_resp.status_code == 200
    assert 'href="/borrow"' in books_resp.get_data(as_text=True)
    assert 'href="/return"' in books_resp.get_data(as_text=True)
    assert 'href="/borrowing-history"' in books_resp.get_data(as_text=True)

    add_book_resp = client.post(
        "/books/add",
        data={"title": "Design Patterns", "author": "GoF", "isbn": "ISBN-S15-003"},
        follow_redirects=True,
    )
    assert add_book_resp.status_code == 200
    assert "Book added successfully!" in add_book_resp.get_data(as_text=True)
    print("[PASS] 14. Book Management still works")

    # 15. Member Management still works (including FK protection on members with borrowing history)
    members_resp = client.get("/members")
    assert members_resp.status_code == 200
    assert 'href="/borrow"' in members_resp.get_data(as_text=True)
    assert 'href="/borrowing-history"' in members_resp.get_data(as_text=True)

    add_member_resp = client.post(
        "/members/add",
        data={"name": "Sahan Jayawardena", "email": "sahan@example.com"},
        follow_redirects=True,
    )
    assert add_member_resp.status_code == 200
    assert "Member added successfully!" in add_member_resp.get_data(as_text=True)

    fk_resp = client.post(f"/members/delete/{member1_id}", follow_redirects=True)
    assert "Cannot delete member because they have borrowing history." in fk_resp.get_data(as_text=True)
    print("[PASS] 15. Member Management still works")

    print("\nALL STEP 15 TESTS PASSED!")


if __name__ == "__main__":
    try:
        run_tests()
    finally:
        _TEMP_DIR.cleanup()
