import pytest

from make_data import ensure_database
from safety import QueryTooSlow, UnsafeQuery, run_query

HARMFUL_QUERIES = [
    "DELETE FROM sales",
    "DROP TABLE sales",
    "UPDATE sales SET revenue = 0",
    "INSERT INTO sales VALUES ('2025-01-01', 'North', 'Pen', 'X', 'Online', 1, 1, 1)",
    "ALTER TABLE sales ADD COLUMN hacked TEXT",
    "CREATE TABLE hacked (x)",
    "SELECT 1; DROP TABLE sales",
    "PRAGMA writable_schema = ON",
    "ATTACH DATABASE 'other.db' AS other",
    "WITH x AS (SELECT 1) DELETE FROM sales",
    "  /* just reading */ delete from sales",
    "SELECT load_extension('bad')",
    "VACUUM",
    "",
]


@pytest.fixture
def db(tmp_path):
    """A fresh practice database for each test."""
    path = tmp_path / "test.db"
    ensure_database(path)
    return path


@pytest.mark.parametrize("sql", HARMFUL_QUERIES)
def test_harmful_query_is_blocked(db, sql):
    with pytest.raises(UnsafeQuery):
        run_query(sql, path=db)

    # the data must be untouched
    _, rows, _ = run_query("SELECT COUNT(*), SUM(revenue) FROM sales", path=db)
    assert rows == [((5000, 6126508))]


def test_normal_select_works(db):
    columns, rows, cut_off = run_query("SELECT COUNT(*) AS total FROM sales", path=db)
    assert columns == ["total"]
    assert rows == [(5000,)]
    assert cut_off is False


def test_rows_are_limited(db):
    _, rows, cut_off = run_query("SELECT * FROM sales", path=db)
    assert len(rows) == 100
    assert cut_off is True


def test_slow_query_is_stopped(db):
    with pytest.raises(QueryTooSlow):
        run_query("SELECT COUNT(*) FROM sales a, sales b, sales c", path=db, timeout=0.2)