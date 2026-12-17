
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
    def _fetch_members(where_clause="", params=()):

        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute(f"""
                SELECT
                    members.member_id,
                    members.name,
                    members.email,
                    COALESCE(
                        SUM(
                            CASE
                                WHEN borrowings.borrowing_id IS NOT NULL
                                 AND borrowings.return_date IS NULL
                                THEN 1
                                ELSE 0
                            END
                        ),
                        0
                    ) AS active_borrowings,
                    COUNT(borrowings.borrowing_id) AS total_borrowings
                FROM members
                LEFT JOIN borrowings
                    ON members.member_id = borrowings.member_id
                {where_clause}
                GROUP BY members.member_id, members.name, members.email
                ORDER BY members.member_id
            """, params)

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_all_members():
        return MemberRepository._fetch_members()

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
        search_value = f"%{keyword}%"
        return MemberRepository._fetch_members(
            """
            WHERE members.name LIKE ?
               OR members.email LIKE ?
            """,
            (search_value, search_value)
        )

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
