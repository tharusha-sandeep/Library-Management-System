
from database import initialize_database, get_connection


# Create database and tables
initialize_database()


# Connect to database
connection = get_connection()

try:

    cursor = connection.cursor()

    # Check available tables
    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
    """)

    tables = cursor.fetchall()

    print("\nDatabase tables:")

    for table in tables:
        print("-", table["name"])

finally:
    connection.close()
