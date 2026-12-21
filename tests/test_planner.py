import json

import httpx
import pytest

from tracequery.catalog import METRICS
from tracequery.planner import live, offline


@pytest.mark.parametrize("metric", METRICS, ids=lambda metric: metric.id)
def test_offline_routes_each_documented_question(metric):
    plan = offline(metric.question)
    assert plan.metric_id == metric.id
    assert plan.provider == "offline-metric-router"
    assert plan.model is None


def test_ambiguous_and_unsupported_questions_need_clarification():
    assert offline("How much revenue did we make?").status == "needs_clarification"
    assert offline("Forecast next year's demand").status == "needs_clarification"
    assert offline("Delete all orders").status == "refused"
    assert offline("What were gross sales last year?").status == "needs_clarification"
    assert offline("What was net revenue in 2024?").status == "needs_clarification"
    assert offline("What is net revenue this month?").status == "needs_clarification"
    assert offline("Show gross sales today").status == "needs_clarification"


def test_live_provider_configuration_and_schema(monkeypatch):
    monkeypatch.setenv("TRACEQUERY_PROVIDER_URL", "https://example.invalid/v1")
    monkeypatch.setenv("TRACEQUERY_MODEL", "test-model")
    monkeypatch.setenv("TRACEQUERY_API_KEY", "fabricated-test-value")

    def respond(request):
        body = json.loads(request.content)
        assert body["model"] == "test-model"
        assert body["max_tokens"] == 700
        assert "fabricated-test-value" not in body["messages"][0]["content"]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "status": "planned",
                                    "message": "Eligible orders only.",
                                    "metric_id": "order_status",
                                    "sql": "SELECT status, COUNT(*) FROM orders GROUP BY status",
                                }
                            )
                        }
                    }
                ],
                "usage": {"total_tokens": 123},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        plan = live("Show order statuses", client)
    assert plan.provider == "live-provider" and plan.tokens == 123
    monkeypatch.setenv("TRACEQUERY_PROVIDER_URL", "http://public.example/v1")
    with pytest.raises(ValueError):
        live("question")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"choices": []},
        {"choices": [{"message": {"content": "[]"}}]},
        {"choices": [{"message": {"content": "not json"}}]},
        {"choices": [{"message": {"content": '{"status":"success"}'}}]},
    ],
)
def test_bad_provider_outputs_fail_without_exposing_response(monkeypatch, payload):
    monkeypatch.setenv("TRACEQUERY_PROVIDER_URL", "https://example.invalid/v1")
    monkeypatch.setenv("TRACEQUERY_MODEL", "test-model")
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    ) as client:
        with pytest.raises(ValueError, match="invalid plan"):
            live("Show sales", client)
