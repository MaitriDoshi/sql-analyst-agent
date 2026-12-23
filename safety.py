import sqlite3
from pathlib import Path

from make_data import DB_PATH, ensure_database


def open_read_only(path=DB_PATH):
    """Open the database so that nothing can be changed."""
    address = Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(address, uri=True)


def run_query(sql, path=DB_PATH):
    conn = open_read_only(path)
    try:
        cursor = conn.execute(sql)
        columns = [item[0] for item in cursor.description or []]
        rows = cursor.fetchall()
        return columns, rows
    finally:
        conn.close()


if __name__ == "__main__":
    ensure_database()

    columns, rows = run_query("SELECT COUNT(*) FROM sales")
    print("Count:", rows)

    try:
        run_query("DELETE FROM sales")
        print("Problem: the delete worked!")
    except sqlite3.OperationalError as error:
        print("Blocked:", error)