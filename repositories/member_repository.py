
from database import get_connection


class MemberRepository:

    @staticmethod
    def add_member(member):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO members (name, email)
                VALUES (?, ?)
            """, (member.name, member.email))

            connection.commit()

            return cursor.lastrowid

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def get_all_members():

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT * FROM members
                ORDER BY member_id
            """)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_member_by_id(member_id):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT * FROM members
                WHERE member_id = ?
            """, (member_id,))

            member = cursor.fetchone()

            return dict(member) if member else None

        finally:
            connection.close()

    @staticmethod
    def search_members(keyword):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            search_value = f"%{keyword}%"

            cursor.execute("""
                SELECT * FROM members
                WHERE name LIKE ?
                   OR email LIKE ?
                ORDER BY member_id
            """, (search_value, search_value))

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def update_member(member_id, name, email):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                UPDATE members
                SET name = ?, email = ?
                WHERE member_id = ?
            """, (name, email, member_id))

            connection.commit()

            return cursor.rowcount > 0

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    @staticmethod
    def delete_member(member_id):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                DELETE FROM members
                WHERE member_id = ?
            """, (member_id,))

            connection.commit()

            return cursor.rowcount > 0

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()
