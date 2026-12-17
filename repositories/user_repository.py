from werkzeug.security import check_password_hash, generate_password_hash

from database import get_connection


class UserRepository:

    @staticmethod
    def create_user(username, password, role="admin"):

        clean_username = (username or "").strip()
        clean_role = (role or "admin").strip() or "admin"

        if not clean_username:
            raise ValueError("Username cannot be empty.")

        if not password:
            raise ValueError("Password cannot be empty.")

        password_hash = generate_password_hash(password)

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, ?)
            """, (clean_username, password_hash, clean_role))

            connection.commit()

            return cursor.lastrowid

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def get_user_by_username(username):

        clean_username = (username or "").strip()

        if not clean_username:
            return None

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, password_hash, role, created_at
                FROM users
                WHERE username = ?
            """, (clean_username,))

            user = cursor.fetchone()

            return dict(user) if user else None

        finally:
            connection.close()

    @staticmethod
    def get_user_by_id(user_id):

        if user_id is None:
            return None

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, created_at
                FROM users
                WHERE user_id = ?
            """, (user_id,))

            user = cursor.fetchone()

            return dict(user) if user else None

        finally:
            connection.close()

    @staticmethod
    def verify_user_credentials(username, password):

        if not username or not password:
            return None

        user = UserRepository.get_user_by_username(username)

        if user is None:
            return None

        if not check_password_hash(user["password_hash"], password):
            return None

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "role": user["role"],
            "created_at": user["created_at"]
        }

    @staticmethod
    def get_admin_users():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, created_at
                FROM users
                WHERE role = 'admin'
                ORDER BY user_id ASC
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def update_admin_password(user_id, new_password):

        if user_id is None:
            raise ValueError("User ID is required.")

        if not new_password or len(new_password) < 8:
            raise ValueError("Password must be at least 8 characters long.")

        password_hash = generate_password_hash(new_password)

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE users
                SET password_hash = ?
                WHERE user_id = ?
                  AND role = 'admin'
            """, (password_hash, user_id))

            connection.commit()

            return cursor.rowcount == 1

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()
