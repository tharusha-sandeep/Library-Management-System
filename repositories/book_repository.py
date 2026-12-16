
from database import get_connection


class BookRepository:

    @staticmethod
    def add_book(book):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO books (title, author, isbn)
                VALUES (?, ?, ?)
            """, (book.title, book.author, book.isbn))

            connection.commit()

            return cursor.lastrowid

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def get_all_books():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT * FROM books
                ORDER BY book_id
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_book_by_id(book_id):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT * FROM books
                WHERE book_id = ?
            """, (book_id,))

            book = cursor.fetchone()

            return dict(book) if book else None

        finally:
            connection.close()

    @staticmethod
    def search_books(keyword):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            search_value = f"%{keyword}%"

            cursor.execute("""
                SELECT * FROM books
                WHERE title LIKE ?
                   OR author LIKE ?
                   OR isbn LIKE ?
                ORDER BY book_id
            """, (search_value, search_value, search_value))

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def update_book(book_id, title, author, isbn):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE books
                SET title = ?, author = ?, isbn = ?
                WHERE book_id = ?
            """, (title, author, isbn, book_id))

            connection.commit()

            return cursor.rowcount > 0

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def delete_book(book_id):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                DELETE FROM books
                WHERE book_id = ?
            """, (book_id,))

            connection.commit()

            return cursor.rowcount > 0

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()
