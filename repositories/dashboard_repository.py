
from datetime import datetime, timezone

from database import get_connection
from repositories.borrowing_repository import BorrowingRepository


class DashboardRepository:

    @staticmethod
    def _build_date_filter(column_name, start_date=None, end_date=None):
        allowed_columns = {
            "borrow_date",
            "return_date",
            "borrowings.borrow_date"
        }
        if column_name not in allowed_columns:
            raise ValueError(f"Unsupported filter column: {column_name}")

        clauses = []
        params = []

        if start_date:
            clauses.append(f"date({column_name}) >= ?")
            params.append(start_date)

        if end_date:
            clauses.append(f"date({column_name}) <= ?")
            params.append(end_date)

        return clauses, params

    @staticmethod
    def get_dashboard_statistics():
        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT
                    COUNT(*) AS total_books,
                    COALESCE(SUM(CASE WHEN is_available = 0 THEN 1 ELSE 0 END), 0) AS borrowed_books,
                    COALESCE(SUM(CASE WHEN is_available = 1 THEN 1 ELSE 0 END), 0) AS available_books
                FROM books
            """)
            book_stats = cursor.fetchone()

            cursor.execute("SELECT COUNT(*) FROM members")
            total_members = cursor.fetchone()[0]

            cursor.execute("""
                SELECT
                    COUNT(*) AS total_borrowings,
                    COALESCE(SUM(CASE WHEN return_date IS NOT NULL THEN 1 ELSE 0 END), 0) AS returned_borrowings
                FROM borrowings
            """)
            borrowing_stats = cursor.fetchone()

            overdue_borrowings = DashboardRepository.get_overdue_borrowings()

            return {
                "total_books": book_stats["total_books"],
                "total_members": total_members,
                "borrowed_books": book_stats["borrowed_books"],
                "available_books": book_stats["available_books"],
                "overdue_books": len(overdue_borrowings),
                "total_borrowings": borrowing_stats["total_borrowings"],
                "returned_borrowings": borrowing_stats["returned_borrowings"]
            }

        finally:
            connection.close()

    @staticmethod
    def get_recent_borrowings(limit=10):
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
                LIMIT ?
            """, (limit,))

            return [
                BorrowingRepository._enrich_borrowing_record(dict(row))
                for row in cursor.fetchall()
            ]

        finally:
            connection.close()

    @staticmethod
    def get_overdue_borrowings():
        today_utc = datetime.now(timezone.utc).date()
        active_borrowings = BorrowingRepository.get_active_borrowings()
        overdue_list = []

        for borrowing in active_borrowings:
            if not borrowing.get("is_overdue"):
                continue

            due_dt = BorrowingRepository._parse_datetime(
                borrowing.get("due_date")
            )
            overdue_days = (
                (today_utc - due_dt.date()).days
                if due_dt is not None
                else 0
            )
            borrowing["overdue_days"] = max(overdue_days, 1)
            overdue_list.append(borrowing)

        overdue_list.sort(
            key=lambda item: (-item["overdue_days"], item["borrowing_id"])
        )
        return overdue_list

    @staticmethod
    def get_most_borrowed_books(limit=5, start_date=None, end_date=None):
        connection = get_connection()

        try:
            cursor = connection.cursor()
            clauses, params = DashboardRepository._build_date_filter(
                "borrowings.borrow_date",
                start_date,
                end_date
            )
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

            cursor.execute(f"""
                SELECT
                    books.book_id,
                    books.title,
                    books.author,
                    COUNT(borrowings.borrowing_id) AS borrow_count
                FROM borrowings
                JOIN books
                    ON borrowings.book_id = books.book_id
                {where_sql}
                GROUP BY books.book_id, books.title, books.author
                ORDER BY borrow_count DESC, books.book_id ASC
                LIMIT ?
            """, (*params, limit))

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_monthly_borrowing_statistics(start_date=None, end_date=None):
        connection = get_connection()

        try:
            cursor = connection.cursor()
            clauses, params = DashboardRepository._build_date_filter(
                "borrow_date",
                start_date,
                end_date
            )
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

            cursor.execute(f"""
                SELECT
                    strftime('%Y-%m', borrow_date) AS month,
                    COUNT(*) AS count
                FROM borrowings
                {where_sql}
                GROUP BY strftime('%Y-%m', borrow_date)
                ORDER BY month ASC
            """, tuple(params))

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_monthly_return_statistics(start_date=None, end_date=None):
        connection = get_connection()

        try:
            cursor = connection.cursor()
            clauses, params = DashboardRepository._build_date_filter(
                "return_date",
                start_date,
                end_date
            )
            all_clauses = ["return_date IS NOT NULL", *clauses]
            where_sql = f"WHERE {' AND '.join(all_clauses)}"

            cursor.execute(f"""
                SELECT
                    strftime('%Y-%m', return_date) AS month,
                    COUNT(*) AS count
                FROM borrowings
                {where_sql}
                GROUP BY strftime('%Y-%m', return_date)
                ORDER BY month ASC
            """, tuple(params))

            return [dict(row) for row in cursor.fetchall()]

        finally:
            connection.close()

    @staticmethod
    def get_filtered_borrowings(start_date=None, end_date=None):
        connection = get_connection()

        try:
            cursor = connection.cursor()
            clauses, params = DashboardRepository._build_date_filter(
                "borrowings.borrow_date",
                start_date,
                end_date
            )
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

            cursor.execute(f"""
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
                {where_sql}
                ORDER BY borrowings.borrowing_id DESC
            """, tuple(params))

            return [
                BorrowingRepository._enrich_borrowing_record(dict(row))
                for row in cursor.fetchall()
            ]

        finally:
            connection.close()

    @staticmethod
    def get_borrowing_status_distribution(start_date=None, end_date=None):
        records = DashboardRepository.get_filtered_borrowings(
            start_date=start_date,
            end_date=end_date
        )
        distribution = {
            "Borrowed": 0,
            "Returned": 0,
            "Overdue": 0
        }

        for record in records:
            status = record.get("status")
            if status in distribution:
                distribution[status] += 1

        return distribution

    @staticmethod
    def _build_monthly_chart(monthly_borrowings, monthly_returns):
        borrow_map = {item["month"]: item["count"] for item in monthly_borrowings}
        return_map = {item["month"]: item["count"] for item in monthly_returns}
        all_months = sorted(set(borrow_map) | set(return_map))

        return (
            {
                "labels": all_months,
                "borrowings": [borrow_map.get(month, 0) for month in all_months],
                "returns": [return_map.get(month, 0) for month in all_months]
            },
            borrow_map,
            return_map
        )

    @staticmethod
    def get_dashboard_data():
        stats = DashboardRepository.get_dashboard_statistics()
        recent_borrowings = DashboardRepository.get_recent_borrowings(limit=10)
        overdue_borrowings = DashboardRepository.get_overdue_borrowings()
        most_borrowed_books = DashboardRepository.get_most_borrowed_books(
            limit=5
        )
        monthly_borrowings = DashboardRepository.get_monthly_borrowing_statistics()
        monthly_returns = DashboardRepository.get_monthly_return_statistics()
        monthly_chart, _, _ = DashboardRepository._build_monthly_chart(
            monthly_borrowings,
            monthly_returns
        )
        status_distribution = DashboardRepository.get_borrowing_status_distribution()

        return {
            **stats,
            "recent_borrowings": recent_borrowings,
            "overdue_borrowings": overdue_borrowings,
            "most_borrowed_books": most_borrowed_books,
            "monthly_borrowings": monthly_borrowings,
            "monthly_returns": monthly_returns,
            "monthly_chart": monthly_chart,
            "status_distribution": status_distribution
        }

    @staticmethod
    def get_reports_data(start_date=None, end_date=None):
        stats = DashboardRepository.get_dashboard_statistics()
        filtered_borrowings = DashboardRepository.get_filtered_borrowings(
            start_date=start_date,
            end_date=end_date
        )
        most_borrowed_books = DashboardRepository.get_most_borrowed_books(
            limit=5,
            start_date=start_date,
            end_date=end_date
        )
        monthly_borrowings = DashboardRepository.get_monthly_borrowing_statistics(
            start_date=start_date,
            end_date=end_date
        )
        monthly_returns = DashboardRepository.get_monthly_return_statistics(
            start_date=start_date,
            end_date=end_date
        )

        status_distribution = {
            "Borrowed": 0,
            "Returned": 0,
            "Overdue": 0
        }
        for record in filtered_borrowings:
            status = record.get("status")
            if status in status_distribution:
                status_distribution[status] += 1

        current_month = datetime.now(timezone.utc).strftime("%Y-%m")
        monthly_chart, borrow_map, return_map = DashboardRepository._build_monthly_chart(
            monthly_borrowings,
            monthly_returns
        )

        borrowings_this_month = borrow_map.get(current_month, 0)
        returns_this_month = return_map.get(current_month, 0)

        if start_date or end_date:
            all_borrow_map = {
                item["month"]: item["count"]
                for item in DashboardRepository.get_monthly_borrowing_statistics()
            }
            all_return_map = {
                item["month"]: item["count"]
                for item in DashboardRepository.get_monthly_return_statistics()
            }
            borrowings_this_month = all_borrow_map.get(current_month, 0)
            returns_this_month = all_return_map.get(current_month, 0)

        return {
            **stats,
            "filtered_total_borrowings": len(filtered_borrowings),
            "borrowings_this_month": borrowings_this_month,
            "returns_this_month": returns_this_month,
            "most_borrowed_books": most_borrowed_books,
            "monthly_borrowings": monthly_borrowings,
            "monthly_returns": monthly_returns,
            "monthly_chart": monthly_chart,
            "status_distribution": status_distribution,
            "filtered_borrowings": filtered_borrowings
        }
