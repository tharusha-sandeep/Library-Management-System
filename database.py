import sqlite3
from pathlib import Path

DATABASE_PATH = Path(__file__).resolve().parent / "library.db"

def get_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    connection.execute("PRAGMA foreign_keys = ON")

    connection.row_factory = sqlite3.Row

    return connection

def initialize_database():

    connection = get_connection()

    try:

        connection.executescript("""

            CREATE TABLE IF NOT EXISTS books (
                book_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                isbn TEXT UNIQUE NOT NULL,
                item_type TEXT NOT NULL DEFAULT 'book',
                is_available INTEGER NOT NULL DEFAULT 1
                    CHECK (is_available IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS members (
                member_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL
            );

            CREATE TABLE IF NOT EXISTS borrowings (
                borrowing_id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                book_id INTEGER NOT NULL,
                borrow_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                return_date TEXT,

                FOREIGN KEY (member_id)
                    REFERENCES members(member_id),

                FOREIGN KEY (book_id)
                    REFERENCES books(book_id)
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'admin',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

        """)


        connection.commit()
        print("Database initialized successfully!")

    finally:
        connection.close()