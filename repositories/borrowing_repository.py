
from datetime import datetime, timedelta, timezone

from database import get_connection


class BorrowingRepository:

    DEFAULT_BORROW_DAYS = 14

    @staticmethod
    def _parse_datetime(value):
        if not value:
            return None

        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(str(value), fmt)
            except ValueError:
                continue

        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            return None

    @staticmethod
    def _enrich_borrowing_record(record):
        borrow_dt = BorrowingRepository._parse_datetime(
            record.get("borrow_date")
        )

        if borrow_dt is not None:
            due_dt = borrow_dt + timedelta(
                days=BorrowingRepository.DEFAULT_BORROW_DAYS
            )
            record["due_date"] = due_dt.strftime("%Y-%m-%d")
        else:
            due_dt = None
            record["due_date"] = ""

        if record.get("return_date"):
            record["status"] = "Returned"
            record["is_overdue"] = False
        elif (
            due_dt is not None
            and datetime.now(timezone.utc).date() > due_dt.date()
        ):
            record["status"] = "Overdue"
            record["is_overdue"] = True
        else:
            record["status"] = "Borrowed"
            record["is_overdue"] = False

        return record

    @staticmethod
    def _finalize_return(cursor, borrowing_id, book_id):
        cursor.execute("""
            UPDATE borrowings
            SET return_date = CURRENT_TIMESTAMP
            WHERE borrowing_id = ?
              AND return_date IS NULL
        """, (borrowing_id,))

        if cursor.rowcount != 1:
            return False

        cursor.execute("""
            UPDATE books
            SET is_available = 1
            WHERE book_id = ?
        """, (book_id,))

        return True

    @staticmethod
    def borrow_book(member_id, book_id):

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")

            cursor = connection.cursor()

            # Check whether the member exists
            cursor.execute("""
                SELECT member_id
                FROM members
                WHERE member_id = ?
            """, (member_id,))

            member = cursor.fetchone()

            if member is None:
                connection.rollback()
                return {
                    "success": False,
                    "message": "Member not found."
                }

            # Check whether the book exists
            cursor.execute("""
                SELECT book_id, is_available
                FROM books
                WHERE book_id = ?
            """, (book_id,))

            book = cursor.fetchone()

            if book is None:
                connection.rollback()
                return {
                    "success": False,
                    "message": "Book not found."
                }

            if not book["is_available"]:
                connection.rollback()
                return {
                    "success": False,
                    "message": "Book is already borrowed."
                }

            # Create borrowing record
            cursor.execute("""
                INSERT INTO borrowings (member_id, book_id)
                VALUES (?, ?)
            """, (member_id, book_id))

            # Update book availability
            cursor.execute("""
                UPDATE books
                SET is_available = 0
                WHERE book_id = ? AND is_available = 1
            """, (book_id,))

            if cursor.rowcount != 1:
                connection.rollback()
                return {
                    "success": False,
                    "message": "Book availability changed. Try again."
                }

            connection.commit()

            return {
                "success": True,
                "message": "Book borrowed successfully."
            }

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def return_book(member_id, book_id):

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")

            cursor = connection.cursor()

            # Find the active borrowing record
            cursor.execute("""
                SELECT borrowing_id
                FROM borrowings
                WHERE member_id = ?
                  AND book_id = ?
                  AND return_date IS NULL
                ORDER BY borrowing_id DESC
                LIMIT 1
            """, (member_id, book_id))

            borrowing = cursor.fetchone()

            if borrowing is None:
                connection.rollback()
                return {
                    "success": False,
                    "message": "No active borrowing record found."
                }

            if not BorrowingRepository._finalize_return(
                cursor,
                borrowing["borrowing_id"],
                book_id
            ):
                connection.rollback()
                return {
                    "success": False,
                    "message": "No active borrowing record found."
                }

            connection.commit()

            return {
                "success": True,
                "message": "Book returned successfully."
            }

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def return_book_by_id(borrowing_id):

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")

            cursor = connection.cursor()

            cursor.execute("""
                SELECT borrowing_id, book_id, return_date
                FROM borrowings
                WHERE borrowing_id = ?
            """, (borrowing_id,))

            borrowing = cursor.fetchone()

            if borrowing is None:
                connection.rollback()
                return {
                    "success": False,
                    "message": "Borrowing record not found."
                }

            if borrowing["return_date"] is not None:
                connection.rollback()
                return {
                    "success": False,
                    "message": "This book has already been returned."
                }

            if not BorrowingRepository._finalize_return(
                cursor,
                borrowing["borrowing_id"],
                borrowing["book_id"]
            ):
                connection.rollback()
                return {
                    "success": False,
                    "message": "This book has already been returned."
                }

            connection.commit()

            return {
                "success": True,
                "message": "Book returned successfully."
            }

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def get_active_borrowings():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT
                    borrowings.borrowing_id,
                    members.member_id,
                    members.name AS member_name,
                    books.book_id,
                    books.title AS book_title,
                    borrowings.borrow_date
                FROM borrowings
                JOIN members
                    ON borrowings.member_id = members.member_id
                JOIN books
                    ON borrowings.book_id = books.book_id
                WHERE borrowings.return_date IS NULL
                ORDER BY borrowings.borrow_date DESC, borrowings.borrowing_id DESC
            """)

            return [
                BorrowingRepository._enrich_borrowing_record(dict(row))
                for row in cursor.fetchall()
            ]

        finally:
            connection.close()

    @staticmethod
    def _fetch_borrowing_history(keyword=None):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            base_query = """
                SELECT
                    borrowings.borrowing_id,
                    members.name AS member_name,
                    books.title AS book_title,
                    borrowings.borrow_date,
                    borrowings.return_date
                FROM borrowings
                JOIN members
                    ON borrowings.member_id = members.member_id
                JOIN books
                    ON borrowings.book_id = books.book_id
            """

            if keyword:
                search_value = f"%{keyword}%"
                cursor.execute(
                    base_query + """
                    WHERE members.name LIKE ?
                       OR books.title LIKE ?
                    ORDER BY borrowings.borrowing_id DESC
                    """,
                    (search_value, search_value)
                )
            else:
                cursor.execute(
                    base_query + """
                    ORDER BY borrowings.borrowing_id DESC
                    """
                )

            return [
                BorrowingRepository._enrich_borrowing_record(dict(row))
                for row in cursor.fetchall()
            ]

        finally:
            connection.close()

    @staticmethod
    def get_borrowing_history():
        return BorrowingRepository._fetch_borrowing_history()

    @staticmethod
    def search_borrowing_history(keyword):
        return BorrowingRepository._fetch_borrowing_history(keyword)
