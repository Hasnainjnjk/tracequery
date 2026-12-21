import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from tracequery.api import create_app
from tracequery.storage import Store, StoreError


def wait(client, identifier):
    for _ in range(200):
        result = client.get("/api/jobs/" + identifier).json()
        if result["status"] not in {"queued", "running"}:
            return result
        time.sleep(0.02)
    raise AssertionError("Worker did not finish")


def test_job_idempotency_and_claim_are_atomic(tmp_path):
    store = Store(tmp_path / "ledger.sqlite")
    identifier, created = store.create("analysis", {"question": "test"}, "fixed-key")
    assert created
    assert store.create("analysis", {"question": "test"}, "fixed-key") == (identifier, False)
    with pytest.raises(StoreError):
        store.create("analysis", {"question": "different"}, "fixed-key")
    with ThreadPoolExecutor(max_workers=5) as pool:
        assert sum(pool.map(lambda _: store.claim(identifier), range(10))) == 1


def test_recovery_marks_interrupted_jobs_failed_and_retains_queue(tmp_path):
    store = Store(tmp_path / "ledger.sqlite")
    running, _ = store.create("analysis", {})
    queued, _ = store.create("analysis", {})
    store.claim(running)
    assert store.recover() == [queued]
    assert store.get(running)["status"] == "failed"
    assert store.get(running)["result"]["code"] == "worker.interrupted"


def test_queue_is_bounded(tmp_path):
    store = Store(tmp_path / "ledger.sqlite")
    for _ in range(20):
        store.create("analysis", {})
    with pytest.raises(StoreError, match="full"):
        store.create("analysis", {})


def test_api_end_to_end_and_idempotent_request(tmp_path, monkeypatch):
    monkeypatch.delenv("TRACEQUERY_PROVIDER_URL", raising=False)
    monkeypatch.delenv("TRACEQUERY_MODEL", raising=False)
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/health").json()["live_available"] is False
        assert client.get("/docs").status_code == 200
        assert "cdn.jsdelivr" not in client.get("/docs").text
        assert client.get("/openapi.json").json()["info"]["title"] == "TraceQuery"
        assert len(client.get("/api/catalog").json()["metrics"]) == 9
        body = {"question": "What is net revenue by month?", "request_id": "same-request"}
        response = client.post("/api/analyses", json=body)
        assert response.status_code == 202
        job = wait(client, response.json()["id"])
        assert job["status"] == "succeeded"
        assert job["result"]["metric"]["id"] == "monthly_net_revenue"
        assert len(job["result"]["rows"]) == 6
        assert client.post("/api/analyses", json=body).json()["id"] == job["id"]
        assert client.post("/api/analyses", json={**body, "question": "Changed"}).status_code == 409
        assert client.get("/api/overview").json()["completed"] == 1
        assert client.get("/api/jobs/missing").status_code == 404
        assert (
            client.post(
                "/api/analyses", json={"question": "Show gross sales", "mode": "live"}
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/analyses", json={"question": "Show gross sales", "unknown": True}
            ).status_code
            == 422
        )
        assert client.post("/api/analyses", json={"question": "x" * 21000}).status_code == 413
        assert (
            client.post(
                "/api/analyses",
                json={"question": "Show sales"},
                headers={"Origin": "https://external.example"},
            ).status_code
            == 403
        )


def test_api_clarifications_guarded_sql_and_evaluation(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        response = client.post("/api/analyses", json={"question": "How much revenue?"})
        assert wait(client, response.json()["id"])["status"] == "needs_clarification"
        response = client.post(
            "/api/analyses", json={"question": "Unsafe SQL request", "sql": "DELETE FROM orders"}
        )
        result = wait(client, response.json()["id"])
        assert result["status"] == "refused" and result["result"]["code"] == "sql.read_only"
        response = client.post("/api/evaluations", json={})
        result = wait(client, response.json()["id"])
        assert result["status"] == "succeeded"
        assert result["result"]["summaries"]["semantic_candidate"]["passed"] == 36
        assert len(client.get("/api/jobs").json()) == 3


def test_static_dashboard_and_setup_fallback(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<h1>Fabricated dashboard fixture</h1>")
    with TestClient(create_app(tmp_path / "data", web_dir=web)) as client:
        assert "Fabricated dashboard fixture" in client.get("/").text
        assert "frame-ancestors 'none'" in client.get("/").headers["content-security-policy"]
    with TestClient(create_app(tmp_path / "data", web_dir=tmp_path / "missing")) as client:
        assert client.get("/").json()["project"] == "TraceQuery"


def test_submitted_query_api_validates_metric_and_keeps_scored_evidence(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for body in ({"metric_id": "gross_sales"}, {"metric_id": "unknown", "sql": "SELECT 0"}):
            assert client.post("/api/evaluations", json=body).status_code == 422
        response = client.post(
            "/api/evaluations", json={"metric_id": "gross_sales", "sql": "SELECT 0"}
        )
        report = wait(client, response.json()["id"])
        assert report["status"] == "succeeded"
        assert report["result"]["summaries"]["semantic_candidate"]["passed"] == 1
