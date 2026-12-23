import sqlite3
from pathlib import Path

from make_data import DB_PATH, ensure_database

# The only things a query is allowed to do
ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


class UnsafeQuery(Exception):
    """Raised when a query is not a single, read-only SELECT."""


def allow_only_reading(action, arg1, arg2, db_name, source):
    if action in ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def open_read_only(path=DB_PATH):
    """Open the database so that nothing can be changed."""
    address = Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(address, uri=True)


def run_query(sql, path=DB_PATH):
    conn = open_read_only(path)
    conn.set_authorizer(allow_only_reading)
    try:
        cursor = conn.execute(sql)
        if cursor.description is None:
            raise UnsafeQuery("That is not a SELECT query.")
        columns = [item[0] for item in cursor.description]
        rows = cursor.fetchall()
        return columns, rows
    except sqlite3.ProgrammingError as error:
        raise UnsafeQuery(f"Only one statement is allowed. ({error})")
    except sqlite3.DatabaseError as error:
        message = str(error)
        if "not authorized" in message or "authorization denied" in message:
            raise UnsafeQuery("Only reading data with SELECT is allowed.")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    ensure_database()

    examples = [
        "SELECT COUNT(*) FROM sales",
        "DELETE FROM sales",
        "SELECT 1; DROP TABLE sales",
        "PRAGMA table_info(sales)",
        "ATTACH DATABASE 'other.db' AS other",
    ]
    for sql in examples:
        try:
            columns, rows = run_query(sql)
            print("ALLOWED:", sql, "->", rows)
        except UnsafeQuery as error:
            print("BLOCKED:", sql, "->", error)