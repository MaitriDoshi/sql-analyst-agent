import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "sales.db"

REGIONS = ["North", "South", "East", "West"]

# product: (category, price of one unit)
PRODUCTS = {
    "Laptop": ("Electronics", 900),
    "Headphones": ("Electronics", 80),
    "Desk": ("Furniture", 250),
    "Chair": ("Furniture", 120),
    "Notebook": ("Stationery", 4),
    "Pen Pack": ("Stationery", 6),
}


def make_rows(count=1000):
    rng = random.Random(42)  # same "random" data every time
    rows = []
    for _ in range(count):
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        region = rng.choice(REGIONS)
        product = rng.choice(list(PRODUCTS))
        category, price = PRODUCTS[product]
        units = rng.randint(1, 10)
        rows.append((day.isoformat(), region, product, category, units, units * price))
    return rows


def ensure_database(path=DB_PATH):
    """Create the database only if it is missing."""
    path = Path(path)
    if path.exists():
        return False

    temp_path = path.with_suffix(".tmp")
    temp_path.unlink(missing_ok=True)

    conn = sqlite3.connect(temp_path)
    conn.execute(
        "CREATE TABLE sales ("
        "date TEXT, region TEXT, product TEXT, category TEXT, "
        "units INTEGER, revenue INTEGER)"
    )
    conn.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?)", make_rows())
    conn.commit()
    conn.close()

    temp_path.replace(path)  # rename only after everything worked
    return True


if __name__ == "__main__":
    created = ensure_database()
    print("Database created." if created else "Database already exists.")

    conn = sqlite3.connect(DB_PATH)
    count, total = conn.execute("SELECT COUNT(*), SUM(revenue) FROM sales").fetchone()
    conn.close()
    print(f"Rows: {count}")
    print(f"Total revenue: {total}")