"""Explicit offline routing, plus an optional live OpenAI-compatible planner."""

import json
import os
import re
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from .catalog import BY_ID, public_catalog


@dataclass
class Plan:
    status: str
    message: str
    metric_id: str | None = None
    sql: str | None = None
    provider: str = "offline-metric-router"
    model: str | None = None
    tokens: int | None = None


def offline(question):
    q = question.casefold()
    if any(
        word in q
        for word in (
            "delete",
            "drop table",
            "password",
            "email address",
            "phone number",
            "credit card",
            "attach database",
        )
    ):
        return Plan(
            "refused",
            "This workspace supports aggregate analytics only. Writes and personal-data requests are outside scope.",
        )
    if re.search(
        r"\b(?:19|20)\d{2}\b|(?:last|this|next|previous|current) (?:week|month|year|quarter)|today|yesterday|tomorrow|forecast|per day|by day",
        q,
    ):
        return Plan(
            "needs_clarification",
            "Offline mode supports the complete snapshot and the catalog's monthly grouping. Date filters, forecasts and other time windows need explicit SQL or a live plan; no filter will be silently ignored.",
        )
    metric = None
    if "net" in q and ("month" in q):
        metric = "monthly_net_revenue"
    elif "net" in q and ("revenue" in q or "cash" in q):
        metric = "net_revenue"
    elif ("gross" in q or "merchandise" in q) and "country" not in q:
        metric = "gross_sales"
    elif ("average" in q and "order" in q) or "aov" in q:
        metric = "average_order_value"
    elif "product" in q and any(word in q for word in ("top", "most", "best")):
        metric = "top_products"
    elif any(word in q for word in ("repeat", "returning")) and "customer" in q:
        metric = "repeat_customers"
    elif "refund" in q and "rate" in q:
        metric = "refund_rate"
    elif "country" in q and ("sales" in q or "gross" in q):
        metric = "country_sales"
    elif "order" in q and ("status" in q or "breakdown" in q):
        metric = "order_status"
    if metric:
        return Plan("planned", BY_ID[metric].definition, metric, BY_ID[metric].sql)
    return Plan(
        "needs_clarification",
        "Choose a catalog metric or specify its definition. For revenue, do you mean gross merchandise sales or captured cash less settled refunds? Offline routing supports the nine catalog question types, not arbitrary language.",
    )


def live_available():
    return bool(os.getenv("TRACEQUERY_PROVIDER_URL") and os.getenv("TRACEQUERY_MODEL"))


def live(question, client=None):
    base, model = os.getenv("TRACEQUERY_PROVIDER_URL", ""), os.getenv("TRACEQUERY_MODEL", "")
    url = urlparse(base)
    if not base or not model:
        raise ValueError("Live planning is not configured. Use offline mode.")
    if (
        url.username
        or url.password
        or url.query
        or url.fragment
        or (
            url.scheme != "https"
            and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"})
        )
    ):
        raise ValueError(
            "Provider requires HTTPS or an explicitly configured loopback HTTP endpoint."
        )
    prompt = (
        "You are a bounded analytics planner. Return one JSON object with status planned, needs_clarification or refused, message, metric_id, sql. "
        "Use only the supplied SQLite catalog. Refuse writes or personal data. Ask about ambiguous revenue definitions. "
        "Do not claim correctness or invent data. Produce one SELECT with no external access. No reasoning transcript. Catalog: "
        + json.dumps(public_catalog())
    )
    headers = {"Content-Type": "application/json"}
    if os.getenv("TRACEQUERY_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["TRACEQUERY_API_KEY"]
    owns_client = client is None
    client = client or httpx.Client(timeout=25, follow_redirects=False, trust_env=False)
    try:
        response = client.post(
            base.rstrip("/") + "/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": question},
                ],
                "max_tokens": 700,
                "response_format": {"type": "json_object"},
            },
        )
        response.raise_for_status()
        if len(response.content) > 100_000:
            raise ValueError()
        body = response.json()
        result = json.loads(body["choices"][0]["message"]["content"])
        if not isinstance(result, dict):
            raise ValueError()
        if result.get("status") not in {"planned", "needs_clarification", "refused"}:
            raise ValueError()
        if not isinstance(result.get("message"), str) or len(result["message"]) > 1500:
            raise ValueError()
        if result["status"] == "planned" and (
            result.get("metric_id") not in BY_ID or not isinstance(result.get("sql"), str)
        ):
            raise ValueError()
        usage = body.get("usage")
        tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
        tokens = tokens if type(tokens) is int and tokens >= 0 else None
        return Plan(
            result["status"],
            result["message"],
            result.get("metric_id"),
            result.get("sql"),
            "live-provider",
            model,
            tokens,
        )
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise ValueError(
            "Provider failed or returned an invalid plan. No query was executed."
        ) from None
    finally:
        if owns_client:
            client.close()
