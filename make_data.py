import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "sales_v2.db"

REGIONS = ["North", "South", "East", "West"]
CHANNELS = ["Online", "Store"]

# product: (category, price of one unit, cost of one unit)
PRODUCTS = {
    "Laptop": ("Electronics", 900, 700),
    "Headphones": ("Electronics", 80, 45),
    "Desk": ("Furniture", 250, 160),
    "Chair": ("Furniture", 120, 70),
    "Notebook": ("Stationery", 4, 2),
    "Pen Pack": ("Stationery", 6, 3),
}


def make_rows(count=5000):
    rng = random.Random(42)  # same "random" data every time
    rows = []
    for _ in range(count):
        day = date(2024, 1, 1) + timedelta(days=rng.randrange(731))  # 2024 and 2025
        region = rng.choice(REGIONS)
        product = rng.choice(list(PRODUCTS))
        category, price, cost = PRODUCTS[product]
        channel = rng.choice(CHANNELS)
        units = rng.randint(1, 10)
        rows.append((day.isoformat(), region, product, category, channel,
                     units, units * price, units * cost))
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
        "date TEXT, region TEXT, product TEXT, category TEXT, channel TEXT, "
        "units INTEGER, revenue INTEGER, cost INTEGER)"
    )
    conn.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?, ?, ?)", make_rows())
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