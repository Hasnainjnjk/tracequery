import os
import statistics
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import __version__, planner
from .catalog import BY_ID, public_catalog
from .fixtures import VARIANTS, records
from .service import Service
from .storage import StoreError


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=1000)
    mode: Literal["offline", "live"] = "offline"
    snapshot: Literal["standard", "split-payments", "pending-refunds", "no-sales"] = "standard"
    sql: str | None = Field(default=None, min_length=1, max_length=8000)
    request_id: str | None = Field(
        default=None, min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$"
    )


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric_id: str | None = None
    sql: str | None = Field(default=None, min_length=1, max_length=8000)

    @model_validator(mode="after")
    def paired_query(self):
        if (self.metric_id is None) != (self.sql is None):
            raise ValueError("Supply both metric_id and sql, or neither for the catalog suite.")
        if self.metric_id is not None and self.metric_id not in BY_ID:
            raise ValueError("Choose a declared metric.")
        return self


def create_app(data_dir=None, web_dir=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.service = Service(Path(data_dir or os.getenv("TRACEQUERY_DATA_DIR", ".local")))
        try:
            yield
        finally:
            app.state.service.close()

    app = FastAPI(
        title="TraceQuery",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        description="Local single-user analytics demonstration. Synthetic data only; not an authenticated multi-tenant service.",
    )

    @app.middleware("http")
    async def boundaries(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin and urlparse(origin).netloc != request.headers.get("host"):
                return JSONResponse(
                    {"detail": "Cross-origin writes are disabled."}, status_code=403
                )
            try:
                declared = int(request.headers.get("content-length", "0"))
            except ValueError:
                return JSONResponse({"detail": "Invalid Content-Length."}, status_code=400)
            if declared > 20_000 or declared < 0:
                return JSONResponse(
                    {"detail": "Request body exceeds the 20 KB limit."}, status_code=413
                )
            chunks = []
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > 20_000:
                    return JSONResponse(
                        {"detail": "Request body exceeds the 20 KB limit."}, status_code=413
                    )
                chunks.append(chunk)
            request._body = b"".join(chunks)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        return response

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "version": __version__,
            "live_available": planner.live_available(),
            "mode": "single-user synthetic demo",
        }

    @app.get("/api/catalog")
    def catalog():
        return {
            **public_catalog(),
            "snapshots": [{"id": key, "name": value} for key, value in VARIANTS.items()],
            "live_available": planner.live_available(),
        }

    @app.get("/api/overview")
    def overview():
        jobs = app.state.service.store.list(1000)
        completed = [
            job for job in jobs if job["kind"] == "analysis" and job["status"] == "succeeded"
        ]
        timings = [job["result"]["elapsed_ms"] for job in completed]
        return {
            "analyses": len([job for job in jobs if job["kind"] == "analysis"]),
            "completed": len(completed),
            "refused": sum(job["status"] == "refused" for job in jobs),
            "active": sum(job["status"] in {"queued", "running"} for job in jobs),
            "p50_query_ms": round(statistics.median(timings), 2) if timings else None,
            "counts": {table: len(rows) for table, rows in records().items()},
            "synthetic": True,
            "history_window": 1000,
        }

    @app.post("/api/analyses", status_code=202)
    def submit(body: AnalysisRequest):
        if body.mode == "live" and not planner.live_available():
            raise HTTPException(
                409, "Live provider is not configured. Offline mode requires no API key."
            )
        payload = body.model_dump(exclude={"request_id"})
        try:
            return app.state.service.submit("analysis", payload, body.request_id)
        except StoreError as error:
            raise HTTPException(409, str(error)) from None

    @app.post("/api/evaluations", status_code=202)
    def evaluate(body: EvaluationRequest):
        try:
            return app.state.service.submit("evaluation", body.model_dump())
        except StoreError as error:
            raise HTTPException(409, str(error)) from None

    @app.get("/api/jobs")
    def jobs(limit: int = Query(default=30, ge=1, le=100)):
        return app.state.service.store.list(limit)

    @app.get("/api/jobs/{identifier}")
    def job(identifier: str):
        result = app.state.service.store.get(identifier)
        if not result:
            raise HTTPException(404, "Job not found.")
        return result

    @app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
    def api_reference():
        rows = "".join(
            f"<tr><td>{escape(method.upper())}</td><td><code>{escape(path)}</code></td><td>{escape(operation.get('summary', ''))}</td></tr>"
            for path, methods in app.openapi()["paths"].items()
            for method, operation in methods.items()
        )
        return (
            """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TraceQuery API reference</title>
        <style>body{font:15px/1.7 system-ui;max-width:900px;margin:60px auto;padding:20px;color:#234137;background:#f7faf6}table{width:100%;border-collapse:collapse;background:white}td,th{padding:15px;border:1px solid #dce7d6;text-align:left}code{font-size:13px}a{color:#366d46}</style>
        <h1>TraceQuery API reference</h1><p>Local single-user synthetic analytics. Jobs are asynchronous: submit, then poll the job URL until its status is terminal.</p><p><a href="/">Workspace</a> · <a href="/openapi.json">Complete OpenAPI JSON schemas</a></p><table><tr><th>Method</th><th>Endpoint</th><th>Operation</th></tr>"""
            + rows
            + """</table><h2>Example</h2><pre><code>POST /api/analyses
        {"question":"What is net revenue by month?","mode":"offline","snapshot":"standard"}</code></pre><p>GET /api/jobs/{id} returns the status and evidence. Local API documentation needs no remote scripts or CDN.</p></html>"""
        )

    distribution = Path(
        web_dir or os.getenv("TRACEQUERY_WEB_DIR", str(Path.cwd() / "frontend" / "dist"))
    )
    if distribution.is_dir():
        app.mount("/", StaticFiles(directory=distribution, html=True), name="dashboard")
    else:

        @app.get("/")
        def setup():
            return {
                "project": "TraceQuery",
                "setup": "Build the frontend: cd frontend && npm ci && npm run build. Then restart the server.",
                "api_docs": "/docs",
            }

    return app


app = create_app()
