
from database import get_connection


class BorrowingRepository:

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

            # Record return date
            cursor.execute("""
                UPDATE borrowings
                SET return_date = CURRENT_TIMESTAMP
                WHERE borrowing_id = ?
            """, (borrowing["borrowing_id"],))

            # Make the book available again
            cursor.execute("""
                UPDATE books
                SET is_available = 1
                WHERE book_id = ?
            """, (book_id,))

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
                ORDER BY borrowings.borrow_date DESC
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_borrowing_history():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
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
                ORDER BY borrowings.borrowing_id DESC
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()
