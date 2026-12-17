
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from database import initialize_database
from models.book import Book
from models.member import Member

from repositories.dashboard_repository import DashboardRepository
from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository
from repositories.borrowing_repository import BorrowingRepository


app = Flask(__name__)
app.secret_key = "librahub-development-key"

initialize_database()


# -------------------------
# Dashboard
# -------------------------

@app.route("/")
def dashboard():

    dashboard_data = DashboardRepository.get_dashboard_data()

    return render_template(
        "dashboard.html",
        **dashboard_data
    )


# -------------------------
# View and Search Books
# -------------------------

@app.route("/books")
def books():

    keyword = request.args.get("q", "").strip()

    if keyword:
        all_books = BookRepository.search_books(keyword)
    else:
        all_books = BookRepository.get_all_books()

    return render_template(
        "books.html",
        books=all_books,
        keyword=keyword
    )


# -------------------------
# Add New Book
# -------------------------

@app.route("/books/add", methods=["GET", "POST"])
def add_book():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()

        if not title or not author or not isbn:
            flash("Please fill in all fields.", "error")

            return render_template("book_form.html", book=None)

        new_book = Book(
            None,
            title,
            author,
            isbn
        )

        try:
            BookRepository.add_book(new_book)

            flash("Book added successfully!", "success")

            return redirect(url_for("books"))

        except sqlite3.IntegrityError:
            flash("This ISBN already exists.", "error")

    return render_template("book_form.html", book=None)


# -------------------------
# Edit Book
# -------------------------

@app.route("/books/edit/<int:book_id>", methods=["GET", "POST"])
def edit_book(book_id):

    book = BookRepository.get_book_by_id(book_id)

    if book is None:
        flash("Book not found.", "error")
        return redirect(url_for("books"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()

        if not title or not author or not isbn:
            flash("Please fill in all fields.", "error")

            return render_template("book_form.html", book=book)

        try:
            BookRepository.update_book(
                book_id,
                title,
                author,
                isbn
            )

            flash("Book updated successfully!", "success")

            return redirect(url_for("books"))

        except sqlite3.IntegrityError:
            flash("This ISBN already belongs to another book.", "error")

    return render_template("book_form.html", book=book)


# -------------------------
# Delete Book
# -------------------------

@app.route("/books/delete/<int:book_id>", methods=["POST"])
def delete_book(book_id):

    print("DELETE ROUTE REACHED:", book_id)

    try:
        deleted = BookRepository.delete_book(book_id)

        print("DELETE RESULT:", deleted)

        if deleted:
            flash("Book deleted successfully!", "success")
        else:
            flash("Book not found.", "error")

    except Exception as e:
        print("DELETE ERROR:", repr(e))
        flash(f"Delete failed: {e}", "error")

    return redirect(url_for("books"))


# -------------------------
# View and Search Members
# -------------------------

@app.route("/members")
def members():

    keyword = request.args.get("q", "").strip()

    if keyword:
        all_members = MemberRepository.search_members(keyword)
    else:
        all_members = MemberRepository.get_all_members()

    return render_template(
        "members.html",
        members=all_members,
        keyword=keyword
    )


# -------------------------
# Add New Member
# -------------------------

@app.route("/members/add", methods=["GET", "POST"])
def add_member():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()

        if not name or not email:
            flash("Please fill in all fields.", "error")

            return render_template(
                "member_form.html",
                member=None,
                name=name,
                email=email
            )

        new_member = Member(
            None,
            name,
            email
        )

        try:
            MemberRepository.add_member(new_member)

            flash("Member added successfully!", "success")

            return redirect(url_for("members"))

        except sqlite3.IntegrityError:
            flash("This email already exists.", "error")

            return render_template(
                "member_form.html",
                member=None,
                name=name,
                email=email
            )

    return render_template("member_form.html", member=None)


# -------------------------
# Edit Member
# -------------------------

@app.route("/members/edit/<int:member_id>", methods=["GET", "POST"])
def edit_member(member_id):

    member = MemberRepository.get_member_by_id(member_id)

    if member is None:
        flash("Member not found.", "error")
        return redirect(url_for("members"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()

        if not name or not email:
            flash("Please fill in all fields.", "error")

            return render_template(
                "member_form.html",
                member=member,
                name=name,
                email=email
            )

        try:
            updated = MemberRepository.update_member(
                member_id,
                name,
                email
            )

            if updated:
                flash("Member updated successfully!", "success")
            else:
                flash("Member not found.", "error")

            return redirect(url_for("members"))

        except sqlite3.IntegrityError:
            flash("This email already belongs to another member.", "error")

            return render_template(
                "member_form.html",
                member=member,
                name=name,
                email=email
            )

    return render_template("member_form.html", member=member)


# -------------------------
# Delete Member
# -------------------------

@app.route("/members/delete/<int:member_id>", methods=["POST"])
def delete_member(member_id):

    try:
        deleted = MemberRepository.delete_member(member_id)

        if deleted:
            flash("Member deleted successfully!", "success")
        else:
            flash("Member not found.", "error")

    except sqlite3.IntegrityError:
        flash(
            "Cannot delete member because they have borrowing history.",
            "error"
        )

    except Exception as e:
        flash(f"Delete failed: {e}", "error")

    return redirect(url_for("members"))


def _get_borrow_form_context(selected_member_id="", selected_book_id=""):
    """Build template context for the borrow book form."""
    now_utc = datetime.now(timezone.utc)
    due_utc = now_utc + timedelta(
        days=BorrowingRepository.DEFAULT_BORROW_DAYS
    )
    available_books = [
        book for book in BookRepository.get_all_books()
        if book["is_available"]
    ]

    return {
        "members": MemberRepository.get_all_members(),
        "books": available_books,
        "borrow_date": now_utc.strftime("%Y-%m-%d"),
        "due_date": due_utc.strftime("%Y-%m-%d"),
        "selected_member_id": str(selected_member_id),
        "selected_book_id": str(selected_book_id)
    }


# -------------------------
# Borrow Book
# -------------------------

@app.route("/borrow", methods=["GET", "POST"])
def borrow_book():

    if request.method == "POST":

        raw_member_id = request.form.get("member_id", "").strip()
        raw_book_id = request.form.get("book_id", "").strip()

        if not raw_member_id or not raw_book_id:
            flash("Please select both a member and a book.", "error")

            return render_template(
                "borrow_book.html",
                **_get_borrow_form_context(raw_member_id, raw_book_id)
            )

        try:
            member_id = int(raw_member_id)
            book_id = int(raw_book_id)
        except ValueError:
            flash("Invalid member or book selection.", "error")

            return render_template(
                "borrow_book.html",
                **_get_borrow_form_context(raw_member_id, raw_book_id)
            )

        try:
            result = BorrowingRepository.borrow_book(member_id, book_id)

            if result["success"]:
                flash(result["message"], "success")
                return redirect(url_for("borrow_book"))

            flash(result["message"], "error")

            return render_template(
                "borrow_book.html",
                **_get_borrow_form_context(raw_member_id, raw_book_id)
            )

        except sqlite3.Error as e:
            flash(f"Borrowing failed: {e}", "error")

            return render_template(
                "borrow_book.html",
                **_get_borrow_form_context(raw_member_id, raw_book_id)
            )

    return render_template(
        "borrow_book.html",
        **_get_borrow_form_context()
    )


# -------------------------
# Return Book
# -------------------------

@app.route("/return", methods=["GET"])
def return_book():

    active_borrowings = BorrowingRepository.get_active_borrowings()

    return render_template(
        "return_book.html",
        borrowings=active_borrowings
    )


@app.route("/return/<int:borrowing_id>", methods=["POST"])
def process_return(borrowing_id):

    try:
        result = BorrowingRepository.return_book_by_id(borrowing_id)

        if result["success"]:
            flash(result["message"], "success")
        else:
            flash(result["message"], "error")

    except sqlite3.Error as e:
        flash(f"Return failed: {e}", "error")

    return redirect(url_for("return_book"))


# -------------------------
# Borrowing History
# -------------------------

@app.route("/borrowing-history", methods=["GET"])
def borrowing_history():

    keyword = request.args.get("q", "").strip()

    if keyword:
        records = BorrowingRepository.search_borrowing_history(keyword)
    else:
        records = BorrowingRepository.get_borrowing_history()

    return render_template(
        "borrowing_history.html",
        borrowings=records,
        keyword=keyword
    )


# -------------------------
# Reports
# -------------------------

@app.route("/reports", methods=["GET"])
def reports():

    raw_start_date = request.args.get("start_date", "").strip()
    raw_end_date = request.args.get("end_date", "").strip()

    start_dt = None
    end_dt = None
    filter_error = False

    if raw_start_date:
        try:
            start_dt = datetime.strptime(raw_start_date, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid start date format. Please use YYYY-MM-DD.", "error")
            filter_error = True

    if raw_end_date:
        try:
            end_dt = datetime.strptime(raw_end_date, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid end date format. Please use YYYY-MM-DD.", "error")
            filter_error = True

    if start_dt and end_dt and start_dt > end_dt:
        flash("Start date cannot be after end date.", "error")
        filter_error = True

    query_start = None if filter_error else (raw_start_date or None)
    query_end = None if filter_error else (raw_end_date or None)

    try:
        reports_data = DashboardRepository.get_reports_data(
            start_date=query_start,
            end_date=query_end
        )
    except sqlite3.Error as e:
        flash(f"Failed to load reports: {e}", "error")
        reports_data = {
            "total_books": 0,
            "total_members": 0,
            "borrowed_books": 0,
            "available_books": 0,
            "overdue_books": 0,
            "total_borrowings": 0,
            "returned_borrowings": 0,
            "filtered_total_borrowings": 0,
            "borrowings_this_month": 0,
            "returns_this_month": 0,
            "most_borrowed_books": [],
            "monthly_borrowings": [],
            "monthly_returns": [],
            "monthly_chart": {"labels": [], "borrowings": [], "returns": []},
            "status_distribution": {"Borrowed": 0, "Returned": 0, "Overdue": 0},
            "filtered_borrowings": []
        }

    return render_template(
        "reports.html",
        **reports_data,
        start_date=raw_start_date,
        end_date=raw_end_date,
        filter_active=bool(query_start or query_end),
        filter_error=filter_error
    )


if __name__ == "__main__":
    app.run(debug=True)
