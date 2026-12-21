import pytest

from tracequery.catalog import BY_ID, METRICS
from tracequery.evaluation import equivalent, run_evaluation
from tracequery.fixtures import VARIANTS, fingerprint, oracle, records
from tracequery.guard import execute


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("metric", METRICS, ids=lambda metric: metric.id)
def test_catalog_matches_independent_oracle(snapshots, variant, metric):
    result = execute(snapshots[variant], metric.sql)
    assert equivalent(result["rows"], oracle(records(variant), metric.id))
    assert not result["truncated"]


def test_reordered_rows_and_alternative_sql_are_accepted(snapshots):
    alternate = "SELECT COALESCE(SUM(i.quantity*i.unit_price_cents),0) FROM order_items i INNER JOIN orders o ON i.order_id=o.order_id WHERE o.status='completed' OR o.status='paid'"
    assert equivalent(
        execute(snapshots["standard"], alternate)["rows"], oracle(records(), "gross_sales")
    )
    assert equivalent([["b", 2], ["a", 1]], [["a", 1], ["b", 2]])
    assert not equivalent([[1], [1]], [[1], [2]])
    assert not equivalent([[None]], [[0]])
    assert not equivalent([[True]], [[1]])
    assert not equivalent([[float("inf")]], [[1]])


def test_fixtures_are_deterministic_and_counterexamples_are_distinct():
    assert fingerprint(records()) == fingerprint(records())
    assert len({fingerprint(records(variant)) for variant in VARIANTS}) == 4
    assert fingerprint(records(seed=2)) != fingerprint(records(seed=3))
    assert oracle(records("standard"), "net_revenue") == oracle(
        records("split-payments"), "net_revenue"
    )
    assert oracle(records("standard"), "net_revenue") == oracle(
        records("pending-refunds"), "net_revenue"
    )
    assert oracle(records("no-sales"), "net_revenue") == [[0]]
    assert oracle(records("no-sales"), "refund_rate") == [[None]]


def test_evaluation_is_a_fixture_comparison_not_a_model_claim():
    report = run_evaluation()
    assert len(report["cases"]) == 36
    assert report["summaries"]["semantic_candidate"]["passed"] == 36
    assert report["summaries"]["naive_baseline"]["accuracy"] < 1
    assert "not live model" in report["label"]


def test_submitted_queries_are_evaluated_against_fresh_seed_oracles():
    report = run_evaluation("gross_sales", BY_ID["gross_sales"].sql)
    assert report["seed"] == 53 and report["source"] == "submitted_sql"
    assert report["summaries"]["semantic_candidate"]["passed"] == 4
    wrong = run_evaluation("gross_sales", "SELECT 0")
    assert wrong["summaries"]["semantic_candidate"]["passed"] == 1
    denied = run_evaluation("gross_sales", "DELETE FROM orders")
    assert denied["summaries"]["semantic_candidate"]["passed"] == 0
    assert all(case["semantic_candidate"]["error"] == "sql.read_only" for case in denied["cases"])
    with pytest.raises(ValueError):
        run_evaluation("unknown", "SELECT 1")
