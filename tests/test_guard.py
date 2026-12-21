import hashlib
import sqlite3

import pytest

from tracequery.guard import QueryError, authorizer, execute, validate


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "DROP TABLE orders",
        "UPDATE orders SET status='paid'",
        "SELECT 1; SELECT 2",
        "PRAGMA table_info(orders)",
        "ATTACH DATABASE 'other.sqlite' AS other",
        "SELECT * FROM sqlite_master",
        "SELECT * FROM other.orders",
        "SELECT * FROM read_csv('file.csv')",
        "SELECT * INTO backup FROM orders",
        "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM t) SELECT * FROM t",
        "SELECT * FROM unknown_table",
        "SELECT X'ff'",
        "",
        "SELECT (",
    ],
)
def test_unsupported_queries_are_rejected(sql):
    with pytest.raises(QueryError):
        validate(sql)


@pytest.mark.parametrize(
    "function",
    [
        "random()",
        "randomblob(10000000)",
        "sqlite_version()",
        "load_extension('example')",
        "writefile('x','y')",
    ],
)
def test_database_rejects_functions_outside_allowlist(snapshots, function):
    with pytest.raises(QueryError):
        execute(snapshots["standard"], "SELECT " + function)


def test_authorizer_denies_writes_even_without_ast_guard():
    for operation in (
        sqlite3.SQLITE_INSERT,
        sqlite3.SQLITE_UPDATE,
        sqlite3.SQLITE_DELETE,
        sqlite3.SQLITE_ATTACH,
        sqlite3.SQLITE_PRAGMA,
        sqlite3.SQLITE_CREATE_TABLE,
    ):
        assert authorizer(operation, "orders", "status", "main", None) == sqlite3.SQLITE_DENY
    assert (
        authorizer(sqlite3.SQLITE_READ, "orders", "made_up_column", "main", None)
        == sqlite3.SQLITE_DENY
    )
    assert authorizer(sqlite3.SQLITE_READ, "orders", "status", "other", None) == sqlite3.SQLITE_DENY
    assert authorizer(sqlite3.SQLITE_READ, "orders", "", "other", None) == sqlite3.SQLITE_DENY
    assert authorizer(sqlite3.SQLITE_READ, "orders", "", None, None) == sqlite3.SQLITE_OK


def test_read_only_execution_preserves_snapshot_and_caps_rows(snapshots):
    path = snapshots["standard"]
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    result = execute(path, "SELECT order_id FROM orders ORDER BY order_id", max_rows=3)
    assert result["rows"] == [[1], [2], [3]]
    assert result["truncated"]
    assert result["snapshot_sha256"] == before == hashlib.sha256(path.read_bytes()).hexdigest()
    assert result["query_plan"]


def test_cartesian_work_is_interrupted(snapshots):
    with pytest.raises(QueryError) as raised:
        execute(
            snapshots["standard"],
            "SELECT COUNT(*) FROM orders a CROSS JOIN orders b CROSS JOIN orders c",
            max_operations=1000,
        )
    assert raised.value.code == "sql.budget"


def test_nonfinite_results_and_oversize_sql_are_rejected(snapshots):
    with pytest.raises(QueryError):
        execute(snapshots["standard"], "SELECT 1e999")
    with pytest.raises(QueryError):
        validate("SELECT " + "x" * 8000)


def test_cte_names_are_case_insensitive(snapshots):
    result = execute(
        snapshots["standard"],
        "WITH eligible AS (SELECT order_id FROM orders) SELECT COUNT(*) FROM ELIGIBLE",
    )
    assert result["rows"] == [[540]]
