import sqlite3
import time
from pathlib import Path

from make_data import DB_PATH, ensure_database

# The only things a query is allowed to do
ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}

MAX_ROWS = 100
TIMEOUT_SECONDS = 2


class UnsafeQuery(Exception):
    """Raised when a query is not a single, read-only SELECT."""


class QueryTooSlow(Exception):
    """Raised when a query runs longer than the time limit."""


def allow_only_reading(action, arg1, arg2, db_name, source):
    if action in ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def open_read_only(path=DB_PATH):
    """Open the database so that nothing can be changed."""
    address = Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(address, uri=True)


def run_query(sql, path=DB_PATH, max_rows=MAX_ROWS, timeout=TIMEOUT_SECONDS):
    """Return (columns, rows, was_cut_off)."""
    conn = open_read_only(path)
    conn.set_authorizer(allow_only_reading)

    # SQLite calls this often while working. Returning True stops the query.
    deadline = time.monotonic() + timeout
    conn.set_progress_handler(lambda: time.monotonic() > deadline, 1000)

    try:
        cursor = conn.execute(sql)
        if cursor.description is None:
            raise UnsafeQuery("That is not a SELECT query.")
        columns = [item[0] for item in cursor.description]
        rows = cursor.fetchmany(max_rows + 1)  # one extra shows if there is more
        return columns, rows[:max_rows], len(rows) > max_rows
    except sqlite3.ProgrammingError as error:
        raise UnsafeQuery(f"Only one statement is allowed. ({error})")
    except sqlite3.DatabaseError as error:
        message = str(error)
        if "not authorized" in message or "authorization denied" in message:
            raise UnsafeQuery("Only reading data with SELECT is allowed.")
        if "interrupted" in message:
            raise QueryTooSlow(f"The query took longer than {timeout} seconds.")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    ensure_database()

    columns, rows, cut_off = run_query("SELECT * FROM sales")
    print("Rows returned:", len(rows), "| Cut off:", cut_off)

    slow_sql = "SELECT COUNT(*) FROM sales a, sales b, sales c"  # 1 billion combinations
    try:
        run_query(slow_sql)
        print("Problem: the slow query finished.")
    except QueryTooSlow as error:
        print("Stopped:", error)

    try:
        run_query("DELETE FROM sales")
        print("Problem: the delete worked!")
    except UnsafeQuery as error:
        print("Blocked:", error)