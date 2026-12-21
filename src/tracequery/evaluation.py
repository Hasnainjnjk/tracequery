"""Execution-result comparison across counterexample snapshots, not SQL string matching."""

import math
import tempfile
import time
from pathlib import Path

from .catalog import BY_ID, METRICS
from .fixtures import VARIANTS, create_snapshot, oracle, records
from .guard import QueryError, execute

NAIVE = {
    "monthly_net_revenue": "SELECT substr(o.ordered_at,1,7) AS month, SUM(p.amount_cents-COALESCE(r.amount_cents,0)) AS net_revenue_cents FROM orders o JOIN payments p ON p.order_id=o.order_id LEFT JOIN refunds r ON r.payment_id=p.payment_id WHERE o.status IN ('paid','completed') AND p.status='captured' GROUP BY 1 ORDER BY 1",
    "net_revenue": "SELECT COALESCE(SUM(p.amount_cents-COALESCE(r.amount_cents,0)),0) AS net_revenue_cents FROM orders o JOIN payments p ON p.order_id=o.order_id LEFT JOIN refunds r ON r.payment_id=p.payment_id WHERE o.status IN ('paid','completed') AND p.status='captured'",
    "average_order_value": "SELECT AVG(i.quantity*i.unit_price_cents) AS average_order_value_cents FROM orders o JOIN order_items i ON i.order_id=o.order_id WHERE o.status IN ('paid','completed')",
    "repeat_customers": "SELECT COUNT(DISTINCT customer_id) AS repeat_customers FROM orders WHERE status IN ('paid','completed')",
    "refund_rate": "SELECT 1.0*COUNT(r.refund_id)/NULLIF(COUNT(p.payment_id),0) AS refund_rate FROM orders o JOIN payments p ON p.order_id=o.order_id LEFT JOIN refunds r ON r.payment_id=p.payment_id WHERE o.status IN ('paid','completed') AND p.status='captured'",
}


def equivalent(actual, expected):
    """Treat rows as a multiset, preserving duplicates and nulls; finite numeric tolerance only."""
    if len(actual) != len(expected):
        return False

    def equal(a, b):
        if len(a) != len(b):
            return False
        for x, y in zip(a, b):
            if type(x) in (int, float) and type(y) in (int, float):
                if (
                    not math.isfinite(x)
                    or not math.isfinite(y)
                    or not math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-7)
                ):
                    return False
            elif type(x) is not type(y) or x != y:
                return False
        return True

    unmatched = list(expected)
    for row in actual:
        match = next((i for i, target in enumerate(unmatched) if equal(row, target)), None)
        if match is None:
            return False
        unmatched.pop(match)
    return not unmatched


def run_evaluation(metric_id=None, candidate_sql=None):
    if (metric_id is None) != (candidate_sql is None) or (
        metric_id is not None and metric_id not in BY_ID
    ):
        raise ValueError("A submitted query requires one declared metric and SQL.")
    metrics = [BY_ID[metric_id]] if metric_id else METRICS
    seed = 53 if candidate_sql is not None else 41
    start = time.perf_counter()
    cases = []
    with tempfile.TemporaryDirectory(prefix="tracequery-eval-") as directory:
        for variant in VARIANTS:
            path = Path(directory) / f"{variant}.sqlite"
            digest = create_snapshot(path, variant, seed)
            source = records(variant, seed)
            for metric in metrics:
                expected = oracle(source, metric.id)
                outcomes = {}
                for name, sql in (
                    ("naive_baseline", NAIVE.get(metric.id, metric.sql)),
                    (
                        "semantic_candidate",
                        candidate_sql if candidate_sql is not None else metric.sql,
                    ),
                ):
                    try:
                        result = execute(path, sql)
                        outcomes[name] = {
                            "passed": not result["truncated"]
                            and equivalent(result["rows"], expected),
                            "rows": result["rows"],
                            "sql": sql,
                            "elapsed_ms": result["elapsed_ms"],
                        }
                    except QueryError as error:
                        outcomes[name] = {
                            "passed": False,
                            "rows": [],
                            "sql": sql,
                            "elapsed_ms": 0,
                            "error": error.code,
                        }
                cases.append(
                    {
                        "id": f"{variant}/{metric.id}",
                        "snapshot": variant,
                        "dataset_sha256": digest,
                        "metric_id": metric.id,
                        "metric": metric.name,
                        "expected": expected,
                        **outcomes,
                    }
                )
    total = len(cases)
    summaries = {
        name: {
            "passed": sum(case[name]["passed"] for case in cases),
            "total": total,
            "accuracy": sum(case[name]["passed"] for case in cases) / total,
        }
        for name in ("naive_baseline", "semantic_candidate")
    }
    return {
        "kind": "evaluation",
        "label": "Submitted SQL on four fresh-seed snapshots; not general model accuracy"
        if candidate_sql is not None
        else "Deterministic SQL fixtures, not live model performance",
        "source": "submitted_sql" if candidate_sql is not None else "catalog_fixture",
        "seed": seed,
        "oracle": "Independent Python aggregation over seeded source records",
        "snapshots": list(VARIANTS),
        "summaries": summaries,
        "cases": cases,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
    }
