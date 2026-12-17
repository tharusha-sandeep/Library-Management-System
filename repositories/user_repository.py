import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

from database import get_connection


class UserRepository:

    ALLOWED_ROLES = ("admin", "staff")
    MIN_PASSWORD_LENGTH = 8

    @staticmethod
    def _validate_role(role):
        clean_role = (role or "").strip().lower()
        if clean_role not in UserRepository.ALLOWED_ROLES:
            raise ValueError("Invalid role. Must be 'admin' or 'staff'.")
        return clean_role

    @staticmethod
    def _validate_active_flag(is_active):
        if isinstance(is_active, bool):
            return 1 if is_active else 0
        if isinstance(is_active, int) and is_active in (0, 1):
            return is_active
        if isinstance(is_active, str) and is_active.strip() in ("0", "1"):
            return int(is_active.strip())
        raise ValueError("Invalid account status.")

    @staticmethod
    def create_user(username, password, role="admin", is_active=1):

        clean_username = (username or "").strip()
        if not clean_username:
            raise ValueError("Username cannot be empty.")

        if not password or len(password) < UserRepository.MIN_PASSWORD_LENGTH:
            raise ValueError(
                f"Password must be at least {UserRepository.MIN_PASSWORD_LENGTH} characters long."
            )

        clean_role = UserRepository._validate_role(role)
        active_flag = UserRepository._validate_active_flag(is_active)
        password_hash = generate_password_hash(password)

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO users (username, password_hash, role, is_active)
                VALUES (?, ?, ?, ?)
            """, (clean_username, password_hash, clean_role, active_flag))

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
                SELECT user_id, username, password_hash, role, is_active, created_at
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
                SELECT user_id, username, role, is_active, created_at
                FROM users
                WHERE user_id = ?
            """, (user_id,))

            user = cursor.fetchone()

            return dict(user) if user else None

        finally:
            connection.close()

    @staticmethod
    def authenticate_user(username, password):

        if not username or not password:
            return None, "Invalid username or password."

        user = UserRepository.get_user_by_username(username)

        if user is None or not check_password_hash(user["password_hash"], password):
            return None, "Invalid username or password."

        if not user.get("is_active"):
            return None, "This account has been deactivated. Please contact an administrator."

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "role": user["role"],
            "is_active": user["is_active"],
            "created_at": user["created_at"]
        }, None

    @staticmethod
    def verify_user_credentials(username, password):

        user, _ = UserRepository.authenticate_user(username, password)
        return user

    @staticmethod
    def get_all_users():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, is_active, created_at
                FROM users
                ORDER BY user_id ASC
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def search_users(keyword):

        clean_keyword = (keyword or "").strip()
        if not clean_keyword:
            return UserRepository.get_all_users()

        connection = get_connection()

        try:
            cursor = connection.cursor()
            search_value = f"%{clean_keyword}%"

            cursor.execute("""
                SELECT user_id, username, role, is_active, created_at
                FROM users
                WHERE username LIKE ?
                   OR role LIKE ?
                ORDER BY user_id ASC
            """, (search_value, search_value))

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_admin_users():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, is_active, created_at
                FROM users
                WHERE role = 'admin'
                ORDER BY user_id ASC
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def count_active_admins(connection=None):

        owns_connection = connection is None
        if owns_connection:
            connection = get_connection()

        try:
            cursor = connection.cursor()
            cursor.execute("""
                SELECT COUNT(*)
                FROM users
                WHERE role = 'admin'
                  AND is_active = 1
            """)
            return cursor.fetchone()[0]

        finally:
            if owns_connection:
                connection.close()

    @staticmethod
    def update_user(
        user_id,
        username,
        role,
        is_active,
        new_password=None,
        acting_user_id=None
    ):

        clean_username = (username or "").strip()
        if not clean_username:
            return {"success": False, "message": "Username cannot be empty."}

        try:
            clean_role = UserRepository._validate_role(role)
            active_flag = UserRepository._validate_active_flag(is_active)
        except ValueError as exc:
            return {"success": False, "message": str(exc)}

        if new_password is not None and new_password != "":
            if len(new_password) < UserRepository.MIN_PASSWORD_LENGTH:
                return {
                    "success": False,
                    "message": f"Password must be at least {UserRepository.MIN_PASSWORD_LENGTH} characters long."
                }
            password_hash = generate_password_hash(new_password)
        else:
            password_hash = None

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, is_active
                FROM users
                WHERE user_id = ?
            """, (user_id,))
            target = cursor.fetchone()

            if target is None:
                connection.rollback()
                return {"success": False, "message": "User not found."}

            if acting_user_id is not None and int(user_id) == int(acting_user_id):
                if target["role"] == "admin" and clean_role != "admin":
                    connection.rollback()
                    return {
                        "success": False,
                        "message": "You cannot demote your own administrator role."
                    }
                if active_flag == 0:
                    connection.rollback()
                    return {
                        "success": False,
                        "message": "You cannot deactivate your own account."
                    }

            was_active_admin = target["role"] == "admin" and target["is_active"] == 1
            will_be_active_admin = clean_role == "admin" and active_flag == 1

            if was_active_admin and not will_be_active_admin:
                if UserRepository.count_active_admins(connection=connection) <= 1:
                    connection.rollback()
                    return {
                        "success": False,
                        "message": "Cannot demote or deactivate the last active administrator."
                    }

            if password_hash is not None:
                cursor.execute("""
                    UPDATE users
                    SET username = ?, role = ?, is_active = ?, password_hash = ?
                    WHERE user_id = ?
                """, (clean_username, clean_role, active_flag, password_hash, user_id))
            else:
                cursor.execute("""
                    UPDATE users
                    SET username = ?, role = ?, is_active = ?
                    WHERE user_id = ?
                """, (clean_username, clean_role, active_flag, user_id))

            connection.commit()

            return {"success": True, "message": "User updated successfully."}

        except sqlite3.IntegrityError:
            connection.rollback()
            return {"success": False, "message": "This username already exists."}

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def set_user_active_status(user_id, is_active, acting_user_id=None):

        try:
            active_flag = UserRepository._validate_active_flag(is_active)
        except ValueError as exc:
            return {"success": False, "message": str(exc)}

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, is_active
                FROM users
                WHERE user_id = ?
            """, (user_id,))
            target = cursor.fetchone()

            if target is None:
                connection.rollback()
                return {"success": False, "message": "User not found."}

            if acting_user_id is not None and int(user_id) == int(acting_user_id) and active_flag == 0:
                connection.rollback()
                return {
                    "success": False,
                    "message": "You cannot deactivate your own account."
                }

            if target["role"] == "admin" and target["is_active"] == 1 and active_flag == 0:
                if UserRepository.count_active_admins(connection=connection) <= 1:
                    connection.rollback()
                    return {
                        "success": False,
                        "message": "Cannot deactivate the last active administrator."
                    }

            cursor.execute("""
                UPDATE users
                SET is_active = ?
                WHERE user_id = ?
            """, (active_flag, user_id))

            connection.commit()

            action_label = "activated" if active_flag == 1 else "deactivated"
            return {
                "success": True,
                "message": f"User '{target['username']}' {action_label} successfully."
            }

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def delete_user(user_id, acting_user_id=None):

        connection = get_connection()

        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.cursor()

            cursor.execute("""
                SELECT user_id, username, role, is_active
                FROM users
                WHERE user_id = ?
            """, (user_id,))
            target = cursor.fetchone()

            if target is None:
                connection.rollback()
                return {"success": False, "message": "User not found."}

            if acting_user_id is not None and int(user_id) == int(acting_user_id):
                connection.rollback()
                return {
                    "success": False,
                    "message": "You cannot delete your own account."
                }

            if target["role"] == "admin" and target["is_active"] == 1:
                if UserRepository.count_active_admins(connection=connection) <= 1:
                    connection.rollback()
                    return {
                        "success": False,
                        "message": "Cannot delete the last active administrator."
                    }

            cursor.execute("""
                DELETE FROM users
                WHERE user_id = ?
            """, (user_id,))

            connection.commit()

            return {
                "success": True,
                "message": f"User '{target['username']}' deleted successfully."
            }

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def update_admin_password(user_id, new_password):

        if user_id is None:
            raise ValueError("User ID is required.")

        if not new_password or len(new_password) < UserRepository.MIN_PASSWORD_LENGTH:
            raise ValueError(
                f"Password must be at least {UserRepository.MIN_PASSWORD_LENGTH} characters long."
            )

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
