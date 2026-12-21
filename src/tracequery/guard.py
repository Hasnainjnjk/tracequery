"""Layered SQL execution restrictions. This is not an OS/process sandbox."""

import hashlib
import math
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import sqlglot
from sqlglot import exp

from .catalog import SCHEMA


class QueryError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def validate(sql):
    if not isinstance(sql, str) or not 1 <= len(sql) <= 8000:
        raise QueryError("sql.length", "Supply one SELECT query of at most 8,000 characters.")
    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except (sqlglot.errors.SqlglotError, RecursionError):
        raise QueryError("sql.parse", "SQL could not be parsed as SQLite.") from None
    if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.Union)):
        raise QueryError("sql.read_only", "Only one SELECT or SELECT UNION is allowed.")
    tree = statements[0]
    nodes = list(tree.walk())
    if len(nodes) > 1000:
        raise QueryError("sql.complexity", "The query exceeds the expression budget.")
    if any(
        node.__class__.__name__
        in {
            "Insert",
            "Update",
            "Delete",
            "Create",
            "Drop",
            "Command",
            "Into",
            "Pragma",
            "Attach",
            "Transaction",
            "Merge",
            "Copy",
            "HexString",
            "ByteString",
        }
        for node in nodes
    ):
        raise QueryError(
            "sql.read_only", "DDL, writes, external access and binary expressions are not allowed."
        )
    if any(node.args.get("recursive") for node in tree.find_all(exp.With)):
        raise QueryError("sql.recursive", "Recursive queries are outside this demo's query budget.")
    aliases = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    tables = set()
    for table in tree.find_all(exp.Table):
        if table.db or table.catalog or not isinstance(table.this, exp.Identifier):
            raise QueryError(
                "sql.catalog", "External catalogs and table-valued functions are not allowed."
            )
        name = table.name.lower()
        if name not in SCHEMA and name not in aliases:
            raise QueryError("sql.table", "A referenced table is outside the analytics catalog.")
        if name in SCHEMA:
            tables.add(name)
    return sql.strip().rstrip(";"), sorted(tables)


FUNCTIONS = {
    "count",
    "sum",
    "avg",
    "min",
    "max",
    "total",
    "coalesce",
    "nullif",
    "round",
    "abs",
    "substr",
    "substring",
    "strftime",
    "date",
    "lower",
    "upper",
    "length",
    "ifnull",
}


def authorizer(action, first, second, database, source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    # SQLite can report COUNT(*) table reads with an empty column and no DB name.
    # No attached DB can exist on this fresh connection; all other reads require main.
    if action == sqlite3.SQLITE_READ and (
        database == "main" or (database is None and second == "")
    ):
        columns = SCHEMA.get((first or "").lower(), {})
        if columns and (not second or second.lower() in columns):
            return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (second or "").lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute(path: Path, sql: str, *, max_rows=200, timeout_ms=750, max_operations=500_000):
    sql, tables = validate(sql)
    if (
        not 1 <= max_rows <= 1000
        or not 0 < timeout_ms <= 5000
        or not 0 < max_operations <= 5_000_000
    ):
        raise QueryError("sql.budget", "Invalid execution budget.")
    start = time.perf_counter()
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    operations = 0

    def progress():
        nonlocal operations
        operations += 1000
        return int(operations > max_operations or (time.perf_counter() - start) * 1000 > timeout_ms)

    try:
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
        ) as con:
            con.execute("PRAGMA query_only=ON")
            con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            con.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 100)
            con.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 100)
            con.set_authorizer(authorizer)
            con.set_progress_handler(progress, 1000)
            plan = [row[3] for row in con.execute("EXPLAIN QUERY PLAN " + sql).fetchall()]
            cursor = con.execute(sql)
            columns = [column[0] for column in cursor.description]
            rows = [list(row) for row in cursor.fetchmany(max_rows + 1)]
            if any(
                isinstance(value, bytes) or (isinstance(value, float) and not math.isfinite(value))
                for row in rows
                for value in row
            ):
                raise QueryError(
                    "sql.result_type", "Only finite JSON-compatible result values are supported."
                )
    except sqlite3.Error as error:
        if "interrupt" in str(error).lower():
            raise QueryError(
                "sql.budget", "The query exceeded its time or instruction budget."
            ) from None
        if "authoriz" in str(error).lower():
            raise QueryError(
                "sql.policy", "Database authorization denied this query or function."
            ) from None
        raise QueryError(
            "sql.execution", "The query could not execute against the declared schema."
        ) from None
    if before != hashlib.sha256(path.read_bytes()).hexdigest():
        raise QueryError(
            "snapshot.changed", "The snapshot changed during execution; result discarded."
        )
    return {
        "columns": columns,
        "rows": rows[:max_rows],
        "row_count": min(len(rows), max_rows),
        "truncated": len(rows) > max_rows,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
        "tables": tables,
        "query_plan": plan,
        "sql": sql,
        "snapshot_sha256": before,
        "policy": {
            "read_only": True,
            "catalog_allowlist": True,
            "max_rows": max_rows,
            "timeout_ms": timeout_ms,
            "max_operations": max_operations,
        },
    }
