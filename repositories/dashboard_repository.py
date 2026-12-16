
from database import get_connection


class DashboardRepository:

    @staticmethod
    def get_dashboard_data():
        connection = get_connection()

        try:
            cursor = connection.cursor()

            # Total number of books
            cursor.execute("SELECT COUNT(*) FROM books")
            total_books = cursor.fetchone()[0]

            # Total number of registered members
            cursor.execute("SELECT COUNT(*) FROM members")
            total_members = cursor.fetchone()[0]

            # Number of currently borrowed books
            cursor.execute("""
                SELECT COUNT(*)
                FROM books
                WHERE is_available = 0
            """)
            borrowed_books = cursor.fetchone()[0]

            # Number of available books
            cursor.execute("""
                SELECT COUNT(*)
                FROM books
                WHERE is_available = 1
            """)
            available_books = cursor.fetchone()[0]

            # Latest five borrowing records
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
                LIMIT 5
            """)

            recent_borrowings = [
                dict(row) for row in cursor.fetchall()
            ]

            return {
                "total_books": total_books,
                "total_members": total_members,
                "borrowed_books": borrowed_books,
                "available_books": available_books,
                "recent_borrowings": recent_borrowings
            }

        finally:
            connection.close()
