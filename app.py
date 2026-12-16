
import sqlite3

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

from repositories.dashboard_repository import DashboardRepository
from repositories.book_repository import BookRepository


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


if __name__ == "__main__":
    app.run(debug=True)
