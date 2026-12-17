
import functools
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

import click
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for
)
from flask_wtf import CSRFProtect, FlaskForm
from flask_wtf.csrf import CSRFError
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired

from database import initialize_database
from models.book import Book
from models.member import Member

from repositories.dashboard_repository import DashboardRepository
from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository
from repositories.borrowing_repository import BorrowingRepository
from repositories.user_repository import UserRepository


app = Flask(__name__)

secret_key = os.environ.get("SECRET_KEY") or os.environ.get("FLASK_SECRET_KEY")
if not secret_key:
    secret_key = secrets.token_hex(32)

app.config["SECRET_KEY"] = secret_key
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.environ.get("SESSION_COOKIE_SECURE", "").lower() == "true"
    ),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8)
)

csrf = CSRFProtect(app)

initialize_database()


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])


def _is_safe_redirect_url(target):
    if not target or target.startswith("//") or "\\" in target:
        return False

    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))

    return (
        test_url.scheme in ("http", "https")
        and ref_url.netloc == test_url.netloc
    )


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.current_user is None:
            flash("Please log in to access this page.", "error")
            next_target = request.full_path.rstrip("?")
            return redirect(url_for("login", next=next_target))
        return view(*args, **kwargs)
    return wrapped_view


def role_required(required_role):
    def decorator(view):
        @functools.wraps(view)
        def wrapped_view(*args, **kwargs):
            if g.current_user is None:
                flash("Please log in to access this page.", "error")
                next_target = request.full_path.rstrip("?")
                return redirect(url_for("login", next=next_target))
            if g.current_user.get("role") != required_role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.current_user = None
    else:
        user = UserRepository.get_user_by_id(user_id)
        if user is None or not user.get("is_active"):
            session.clear()
            g.current_user = None
        else:
            g.current_user = user


@app.context_processor
def inject_current_user():
    return {"current_user": getattr(g, "current_user", None)}


@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    flash("Invalid or expired security token. Please try again.", "error")
    if getattr(g, "current_user", None) is None:
        return render_template(
            "login.html",
            form=LoginForm(),
            next_url=""
        ), 400
    return "Invalid or expired security token. Please refresh and try again.", 400


@app.errorhandler(403)
def handle_forbidden(error):
    return "Access denied. Administrator privileges are required.", 403


# -------------------------
# Authentication
# -------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if g.current_user is not None:
        return redirect(url_for("dashboard"))

    form = LoginForm()
    raw_next = request.args.get("next") or request.form.get("next") or ""
    safe_next = raw_next if _is_safe_redirect_url(raw_next) else ""

    if request.method == "POST":

        if form.validate_on_submit():
            user, auth_error = UserRepository.authenticate_user(
                form.username.data,
                form.password.data
            )

            if user is not None:
                session.clear()
                session.permanent = True
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                session["role"] = user["role"]

                flash(f"Welcome back, {user['username']}!", "success")
                return redirect(safe_next or url_for("dashboard"))

            flash(auth_error or "Invalid username or password.", "error")
        else:
            flash("Please enter both username and password.", "error")

    return render_template(
        "login.html",
        form=form,
        next_url=safe_next
    )


@app.route("/logout", methods=["POST"])
@login_required
def logout():

    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("login"))


def _prompt_validated_password(label):
    password = click.prompt(
        label,
        hide_input=True,
        confirmation_prompt=True
    )
    if len(password) < 8:
        click.echo(
            "Error: Password must be at least 8 characters long.",
            err=True
        )
        raise click.Abort()
    return password


@app.cli.command("create-admin")
def create_admin_command():
    """Create an administrator account securely."""
    username = click.prompt("Admin username", type=str).strip()
    if not username:
        click.echo("Error: Username cannot be empty.", err=True)
        raise click.Abort()

    if UserRepository.get_user_by_username(username) is not None:
        click.echo(f"Error: Username '{username}' already exists.", err=True)
        raise click.Abort()

    password = _prompt_validated_password("Admin password")

    try:
        UserRepository.create_user(username, password, role="admin")
    except sqlite3.IntegrityError:
        click.echo(f"Error: Username '{username}' already exists.", err=True)
        raise click.Abort()

    click.echo(f"Admin account '{username}' created successfully.")


@app.cli.command("reset-admin-password")
@click.option(
    "--username",
    default=None,
    help="Optional username when multiple admin accounts exist."
)
def reset_admin_password_command(username):
    """Reset the password for an existing administrator account securely."""
    admins = UserRepository.get_admin_users()
    if not admins:
        click.echo(
            "Error: No admin account found. Run 'flask --app app create-admin' first.",
            err=True
        )
        raise click.Abort()

    if username:
        clean_username = username.strip()
        target_admin = next(
            (admin for admin in admins if admin["username"] == clean_username),
            None
        )
        if target_admin is None:
            click.echo(
                f"Error: Admin account '{clean_username}' not found.",
                err=True
            )
            raise click.Abort()
    elif len(admins) == 1:
        target_admin = admins[0]
        click.echo(f"Found admin account: {target_admin['username']}")
    else:
        admin_names = ", ".join(admin["username"] for admin in admins)
        click.echo(f"Multiple admin accounts found: {admin_names}")
        chosen = click.prompt("Admin username", type=str).strip()
        target_admin = next(
            (admin for admin in admins if admin["username"] == chosen),
            None
        )
        if target_admin is None:
            click.echo(
                f"Error: Admin account '{chosen}' not found.",
                err=True
            )
            raise click.Abort()

    new_password = _prompt_validated_password("New admin password")
    updated = UserRepository.update_admin_password(
        target_admin["user_id"],
        new_password
    )

    if not updated:
        click.echo("Error: Failed to update admin password.", err=True)
        raise click.Abort()

    click.echo(
        f"Password for admin account '{target_admin['username']}' updated successfully."
    )


# -------------------------
# Dashboard
# -------------------------

@app.route("/")
@login_required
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
@login_required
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
@login_required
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
@login_required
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
@login_required
@role_required("admin")
def delete_book(book_id):

    try:
        deleted = BookRepository.delete_book(book_id)

        if deleted:
            flash("Book deleted successfully!", "success")
        else:
            flash("Book not found.", "error")

    except sqlite3.IntegrityError:
        flash(
            "Cannot delete book because it has borrowing history.",
            "error"
        )

    except Exception:
        app.logger.exception("Unexpected error while deleting book %s", book_id)
        flash("Unable to delete book due to an unexpected error.", "error")

    return redirect(url_for("books"))


# -------------------------
# View and Search Members
# -------------------------

@app.route("/members")
@login_required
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
@login_required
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
@login_required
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
@login_required
@role_required("admin")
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

    except Exception:
        app.logger.exception("Unexpected error while deleting member %s", member_id)
        flash("Unable to delete member due to an unexpected error.", "error")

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
@login_required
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

        except sqlite3.Error:
            app.logger.exception("Database error during borrow_book")
            flash("Unable to complete borrowing due to a database error.", "error")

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
@login_required
def return_book():

    active_borrowings = BorrowingRepository.get_active_borrowings()

    return render_template(
        "return_book.html",
        borrowings=active_borrowings
    )


@app.route("/return/<int:borrowing_id>", methods=["POST"])
@login_required
def process_return(borrowing_id):

    try:
        result = BorrowingRepository.return_book_by_id(borrowing_id)

        if result["success"]:
            flash(result["message"], "success")
        else:
            flash(result["message"], "error")

    except sqlite3.Error:
        app.logger.exception("Database error during process_return")
        flash("Unable to return book due to a database error.", "error")

    return redirect(url_for("return_book"))


# -------------------------
# Borrowing History
# -------------------------

@app.route("/borrowing-history", methods=["GET"])
@login_required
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
@login_required
@role_required("admin")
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
    except sqlite3.Error:
        app.logger.exception("Database error while loading reports")
        flash("Unable to load reports due to a database error.", "error")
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


# -------------------------
# User Management (Admin Only)
# -------------------------

@app.route("/users", methods=["GET"])
@login_required
@role_required("admin")
def users():

    keyword = request.args.get("q", "").strip()

    if keyword:
        all_users = UserRepository.search_users(keyword)
    else:
        all_users = UserRepository.get_all_users()

    active_admin_count = UserRepository.count_active_admins()

    return render_template(
        "users.html",
        users=all_users,
        keyword=keyword,
        active_admin_count=active_admin_count
    )


@app.route("/users/add", methods=["GET", "POST"])
@login_required
@role_required("admin")
def add_user():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        role = request.form.get("role", "").strip().lower()
        raw_is_active = request.form.get("is_active", "1").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_state = {
            "username": username,
            "role": role or "staff",
            "is_active": raw_is_active
        }

        if not username or not password or not confirm_password:
            flash("Please fill in all required fields.", "error")
            return render_template("user_form.html", user=None, **form_state)

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("user_form.html", user=None, **form_state)

        try:
            UserRepository.create_user(
                username,
                password,
                role=role,
                is_active=raw_is_active
            )

            flash(f"User '{username}' created successfully!", "success")
            return redirect(url_for("users"))

        except sqlite3.IntegrityError:
            flash("This username already exists.", "error")
            return render_template("user_form.html", user=None, **form_state)

        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("user_form.html", user=None, **form_state)

    return render_template(
        "user_form.html",
        user=None,
        username="",
        role="staff",
        is_active="1"
    )


@app.route("/users/edit/<int:user_id>", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_user(user_id):

    target_user = UserRepository.get_user_by_id(user_id)

    if target_user is None:
        flash("User not found.", "error")
        return redirect(url_for("users"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        role = request.form.get("role", "").strip().lower()
        raw_is_active = request.form.get("is_active", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_state = {
            "username": username,
            "role": role,
            "is_active": raw_is_active
        }

        if not username:
            flash("Username cannot be empty.", "error")
            return render_template(
                "user_form.html",
                user=target_user,
                active_admin_count=UserRepository.count_active_admins(),
                **form_state
            )

        if (password or confirm_password) and password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template(
                "user_form.html",
                user=target_user,
                active_admin_count=UserRepository.count_active_admins(),
                **form_state
            )

        result = UserRepository.update_user(
            user_id=user_id,
            username=username,
            role=role,
            is_active=raw_is_active,
            new_password=password or None,
            acting_user_id=g.current_user["user_id"]
        )

        if result["success"]:
            flash(result["message"], "success")
            return redirect(url_for("users"))

        flash(result["message"], "error")
        return render_template(
            "user_form.html",
            user=target_user,
            active_admin_count=UserRepository.count_active_admins(),
            **form_state
        )

    return render_template(
        "user_form.html",
        user=target_user,
        active_admin_count=UserRepository.count_active_admins(),
        username=target_user["username"],
        role=target_user["role"],
        is_active=str(target_user["is_active"])
    )


@app.route("/users/toggle-status/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user_status(user_id):

    target_user = UserRepository.get_user_by_id(user_id)

    if target_user is None:
        flash("User not found.", "error")
        return redirect(url_for("users"))

    if "is_active" in request.form:
        next_status = request.form.get("is_active", "").strip()
    else:
        next_status = 0 if target_user["is_active"] else 1

    result = UserRepository.set_user_active_status(
        user_id=user_id,
        is_active=next_status,
        acting_user_id=g.current_user["user_id"]
    )

    flash(result["message"], "success" if result["success"] else "error")
    return redirect(url_for("users"))


@app.route("/users/delete/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def delete_user(user_id):

    result = UserRepository.delete_user(
        user_id=user_id,
        acting_user_id=g.current_user["user_id"]
    )

    flash(result["message"], "success" if result["success"] else "error")
    return redirect(url_for("users"))


if __name__ == "__main__":
    app.run(debug=True)
