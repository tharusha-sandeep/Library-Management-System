import json
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import database

_TEMP_DIR = tempfile.TemporaryDirectory()
_TEST_DB_PATH = Path(_TEMP_DIR.name) / "test_step16.db"
database.DATABASE_PATH = _TEST_DB_PATH

import app as flask_app
from models.book import Book
from models.member import Member
from repositories.book_repository import BookRepository
from repositories.borrowing_repository import BorrowingRepository
from repositories.dashboard_repository import DashboardRepository
from repositories.member_repository import MemberRepository
from repositories.user_repository import UserRepository


def _authenticate_test_client(client):
    UserRepository.create_user("step16admin", "Step16Pass123!", role="admin")
    login_html = client.get("/login").get_data(as_text=True)
    csrf_token = re.search(
        r'name="csrf_token"[^>]*value="([^"]+)"',
        login_html,
    ).group(1)
    resp = client.post(
        "/login",
        data={
            "username": "step16admin",
            "password": "Step16Pass123!",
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

    # 1. Dashboard loads successfully (empty DB state)
    resp = client.get("/")
    assert resp.status_code == 200
    empty_dash = resp.get_data(as_text=True)
    assert "No overdue books at the moment." in empty_dash
    assert "No borrowing records found." in empty_dash
    assert "No borrowing data available yet." in empty_dash
    assert 'href="/reports"' in empty_dash
    print("[PASS] 1. Dashboard loads cleanly with empty database states")

    # Seed 6 books and 3 members
    book_ids = [
        BookRepository.add_book(Book(None, f"Book {i}", f"Author {i}", f"ISBN-S16-{i:03d}"))
        for i in range(1, 7)
    ]
    member_ids = [
        MemberRepository.add_member(Member(None, f"Member {i}", f"member{i}@example.com"))
        for i in range(1, 4)
    ]

    # Create controlled borrowing transactions:
    # - Book 1 borrowed 3 times (twice returned, once active non-overdue)
    # - Book 2 borrowed 2 times (once returned, once active overdue by 5 days)
    # - Book 3 borrowed 1 time (active overdue by 2 days)
    # - Book 4 borrowed 1 time (returned)
    # - Book 5 borrowed 1 time (returned)
    # - Book 6 borrowed 1 time (returned) -> tests top 5 limit when 6 books have borrowings!
    now_utc = datetime.now(timezone.utc)
    last_month = (now_utc.replace(day=1) - timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")
    last_month_ret = (now_utc.replace(day=1) - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S")
    today_ts = now_utc.strftime("%Y-%m-%d %H:%M:%S")
    overdue_19_days = (now_utc - timedelta(days=19)).strftime("%Y-%m-%d %H:%M:%S")
    overdue_16_days = (now_utc - timedelta(days=16)).strftime("%Y-%m-%d %H:%M:%S")

    conn = database.get_connection()
    try:
        # Book 1: 2 past returned + 1 active current
        conn.execute(
            "INSERT INTO borrowings (member_id, book_id, borrow_date, return_date) VALUES (?, ?, ?, ?)",
            (member_ids[0], book_ids[0], last_month, last_month_ret),
        )
        conn.execute(
            "INSERT INTO borrowings (member_id, book_id, borrow_date, return_date) VALUES (?, ?, ?, ?)",
            (member_ids[1], book_ids[0], last_month, last_month_ret),
        )
        # Book 2: 1 past returned
        conn.execute(
            "INSERT INTO borrowings (member_id, book_id, borrow_date, return_date) VALUES (?, ?, ?, ?)",
            (member_ids[0], book_ids[1], last_month, last_month_ret),
        )
        # Books 4, 5, 6: 1 returned each
        for idx in (3, 4, 5):
            conn.execute(
                "INSERT INTO borrowings (member_id, book_id, borrow_date, return_date) VALUES (?, ?, ?, ?)",
                (member_ids[2], book_ids[idx], today_ts, today_ts),
            )
        conn.commit()
    finally:
        conn.close()

    # Now issue active borrowings via BorrowingRepository
    assert BorrowingRepository.borrow_book(member_ids[0], book_ids[0])["success"] is True  # current (Borrowed)
    assert BorrowingRepository.borrow_book(member_ids[1], book_ids[1])["success"] is True  # will be 5 days overdue
    assert BorrowingRepository.borrow_book(member_ids[2], book_ids[2])["success"] is True  # will be 2 days overdue

    # Age active loans for Book 2 and Book 3 to make them overdue
    conn = database.get_connection()
    try:
        conn.execute(
            "UPDATE borrowings SET borrow_date = ? WHERE book_id = ? AND return_date IS NULL",
            (overdue_19_days, book_ids[1]),
        )
        conn.execute(
            "UPDATE borrowings SET borrow_date = ? WHERE book_id = ? AND return_date IS NULL",
            (overdue_16_days, book_ids[2]),
        )
        conn.commit()
    finally:
        conn.close()

    # 2–7. Verify all Dashboard statistics dynamically
    stats = DashboardRepository.get_dashboard_statistics()
    assert stats["total_books"] == 6, stats
    assert stats["total_members"] == 3, stats
    assert stats["available_books"] == 3, stats
    assert stats["borrowed_books"] == 3, stats
    assert stats["overdue_books"] == 2, stats
    assert stats["total_borrowings"] == 9, stats
    assert stats["returned_borrowings"] == 6, stats
    print("[PASS] 2-7. All dashboard statistics match SQLite data accurately")

    # 8. Recent borrowing activity displays correctly (up to 10 records, due date, return date, status)
    recent = DashboardRepository.get_recent_borrowings(limit=10)
    assert len(recent) == 9
    assert recent[0]["due_date"] != ""
    assert any(r["status"] == "Overdue" for r in recent)
    assert any(r["status"] == "Returned" for r in recent)
    assert any(r["status"] == "Borrowed" for r in recent)

    dash_html = client.get("/").get_data(as_text=True)
    assert "View All" in dash_html
    assert 'href="/borrowing-history"' in dash_html
    assert "Overdue Books" in dash_html
    assert "Most Borrowed Books" in dash_html
    print("[PASS] 8. Recent borrowing activity displays enriched records and View All link")

    # 9. Overdue books are calculated correctly (5 days and 2 days overdue)
    overdue = DashboardRepository.get_overdue_borrowings()
    assert len(overdue) == 2
    assert overdue[0]["book_title"] == "Book 2" and overdue[0]["overdue_days"] == 5
    assert overdue[1]["book_title"] == "Book 3" and overdue[1]["overdue_days"] == 2
    assert "5 days" in dash_html
    assert "2 days" in dash_html
    assert 'href="/return"' in dash_html
    print("[PASS] 9. Overdue books and overdue days calculated accurately")

    # 10. Most borrowed books sorted descending and limited to top 5
    top_books = DashboardRepository.get_most_borrowed_books(limit=5)
    assert len(top_books) == 5
    assert top_books[0]["title"] == "Book 1" and top_books[0]["borrow_count"] == 3
    assert top_books[1]["title"] == "Book 2" and top_books[1]["borrow_count"] == 2
    assert all(top_books[i]["borrow_count"] >= top_books[i + 1]["borrow_count"] for i in range(len(top_books) - 1))
    print("[PASS] 10. Most borrowed books aggregated, sorted descending, and limited to 5")

    # 11. Reports page loads successfully with real Chart.js JSON data
    rep_resp = client.get("/reports")
    assert rep_resp.status_code == 200
    rep_html = rep_resp.get_data(as_text=True)
    assert "Monthly Borrowing Activity" in rep_html
    assert "Borrowing Status Distribution" in rep_html
    assert "Most Borrowed Books" in rep_html
    assert "monthlyActivityChart" in rep_html
    assert "statusDistributionChart" in rep_html
    assert "mostBorrowedChart" in rep_html

    match = re.search(
        r'<script id="reports-chart-data" type="application/json">\s*(.*?)\s*</script>',
        rep_html,
        re.DOTALL,
    )
    assert match is not None
    chart_payload = json.loads(match.group(1))
    print("[PASS] 11. Reports page loads with embedded SQLite chart payload")

    # 12. Monthly borrowing statistics are accurate
    monthly_b = DashboardRepository.get_monthly_borrowing_statistics()
    monthly_r = DashboardRepository.get_monthly_return_statistics()
    assert sum(m["count"] for m in monthly_b) == 9
    assert sum(m["count"] for m in monthly_r) == 6
    assert sum(chart_payload["monthly"]["borrowings"]) == 9
    assert sum(chart_payload["monthly"]["returns"]) == 6
    print("[PASS] 12. Monthly borrowing and return statistics are accurate")

    # 13. Borrowing status distribution is accurate
    dist = DashboardRepository.get_borrowing_status_distribution()
    assert dist == {"Borrowed": 1, "Returned": 6, "Overdue": 2}, dist
    assert chart_payload["status"] == dist
    print("[PASS] 13. Borrowing status distribution is accurate")

    # 14. Date filtering works correctly on /reports
    today_str = now_utc.strftime("%Y-%m-%d")
    filtered_resp = client.get(f"/reports?start_date={today_str}&end_date={today_str}")
    assert filtered_resp.status_code == 200
    filtered_html = filtered_resp.get_data(as_text=True)
    f_match = re.search(
        r'<script id="reports-chart-data" type="application/json">\s*(.*?)\s*</script>',
        filtered_html,
        re.DOTALL,
    )
    assert f_match is not None
    f_payload = json.loads(f_match.group(1))
    # Only the 4 today transactions (3 returned + 1 active Book 1) fall in today..today
    assert f_payload["status"] == {"Borrowed": 1, "Returned": 3, "Overdue": 0}, f_payload["status"]
    print("[PASS] 14. Reports date filtering works accurately")

    # 15. Invalid date ranges and invalid formats are rejected
    bad_range = client.get("/reports?start_date=2026-12-31&end_date=2026-01-01")
    assert bad_range.status_code == 200
    assert "Start date cannot be after end date." in bad_range.get_data(as_text=True)

    bad_format = client.get("/reports?start_date=not-a-date")
    assert bad_format.status_code == 200
    assert "Invalid start date format." in bad_format.get_data(as_text=True)
    print("[PASS] 15. Invalid date formats and reversed date ranges rejected cleanly")

    # 16. Dashboard updates dynamically after returning an overdue book
    overdue_book2_loan = next(b for b in overdue if b["book_title"] == "Book 2")
    ret_resp = client.post(f"/return/{overdue_book2_loan['borrowing_id']}", follow_redirects=True)
    assert "Book returned successfully." in ret_resp.get_data(as_text=True)

    stats_after = DashboardRepository.get_dashboard_statistics()
    assert stats_after["available_books"] == 4
    assert stats_after["borrowed_books"] == 2
    assert stats_after["overdue_books"] == 1
    assert stats_after["returned_borrowings"] == 7
    dash_after_html = client.get("/").get_data(as_text=True)
    assert "Book 3" in dash_after_html
    print("[PASS] 16. Dashboard statistics and overdue section update after returning a book")

    # 17. Book Management still works & includes Reports sidebar link
    books_resp = client.get("/books")
    assert books_resp.status_code == 200
    assert 'href="/reports"' in books_resp.get_data(as_text=True)
    assert 'href="/reports"' in client.get("/books/add").get_data(as_text=True)
    print("[PASS] 17. Book Management works and includes Reports navigation")

    # 18. Member Management still works & includes Reports sidebar link
    members_resp = client.get("/members")
    assert members_resp.status_code == 200
    assert 'href="/reports"' in members_resp.get_data(as_text=True)
    assert 'href="/reports"' in client.get("/members/add").get_data(as_text=True)
    print("[PASS] 18. Member Management works and includes Reports navigation")

    # 19. Borrowing and Returning still work & include Reports sidebar link
    borrow_resp = client.get("/borrow")
    assert borrow_resp.status_code == 200
    assert 'href="/reports"' in borrow_resp.get_data(as_text=True)
    return_resp = client.get("/return")
    assert return_resp.status_code == 200
    assert 'href="/reports"' in return_resp.get_data(as_text=True)
    print("[PASS] 19. Borrow and Return pages work and include Reports navigation")

    # 20. Borrowing History still works & includes Reports sidebar link
    hist_resp = client.get("/borrowing-history?q=Book+1")
    assert hist_resp.status_code == 200
    hist_html = hist_resp.get_data(as_text=True)
    assert "Book 1" in hist_html
    assert 'href="/reports"' in hist_html
    print("[PASS] 20. Borrowing History search works and includes Reports navigation")

    print("\nALL STEP 16 TESTS PASSED!")


if __name__ == "__main__":
    try:
        run_tests()
    finally:
        _TEMP_DIR.cleanup()
