import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from . import planner
from .catalog import BY_ID
from .evaluation import run_evaluation
from .fixtures import VARIANTS, create_snapshot, fingerprint, records
from .guard import QueryError, execute
from .storage import Store


class Service:
    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.snapshots = {}
        for variant in VARIANTS:
            digest = fingerprint(records(variant))
            path = directory / f"{variant}-{digest[:12]}.sqlite"
            if not path.exists():
                create_snapshot(path, variant)
            self.snapshots[variant] = {"path": path, "dataset_sha256": digest}
        self.store = Store(directory / "ledger.sqlite")
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="tracequery")
        for identifier in self.store.recover():
            self.pool.submit(self.process, identifier)

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=False)

    def submit(self, kind, payload, request_id=None):
        identifier, created = self.store.create(kind, payload, request_id)
        if created:
            self.pool.submit(self.process, identifier)
        return self.store.get(identifier)

    def process(self, identifier):
        if not self.store.claim(identifier):
            return
        job = self.store.get(identifier)
        traces = []
        start = time.perf_counter()

        def trace(stage, detail, elapsed=0):
            traces.append({"stage": stage, "detail": detail, "elapsed_ms": round(elapsed, 2)})

        try:
            if job["kind"] == "evaluation":
                self.store.finish(
                    identifier,
                    "succeeded",
                    run_evaluation(job["payload"].get("metric_id"), job["payload"].get("sql")),
                )
                return
            payload = job["payload"]
            if payload.get("sql"):
                plan = planner.Plan(
                    "planned",
                    "User-supplied SQL; no semantic correctness is inferred.",
                    sql=payload["sql"],
                    provider="sql-editor",
                )
            else:
                tick = time.perf_counter()
                plan = (
                    planner.live(payload["question"])
                    if payload["mode"] == "live"
                    else planner.offline(payload["question"])
                )
                trace(
                    "plan", f"{plan.provider}: {plan.status}", (time.perf_counter() - tick) * 1000
                )
            if plan.status != "planned":
                self.store.finish(
                    identifier,
                    plan.status,
                    {"plan": asdict(plan), "traces": traces, "message": plan.message},
                )
                return
            snapshot = self.snapshots[payload["snapshot"]]
            trace("scope", f"Six allowlisted analytics tables; snapshot {payload['snapshot']}.")
            result = execute(snapshot["path"], plan.sql)
            trace(
                "execute",
                f"{result['row_count']} rows; database authorization and read-only connection enforced.",
                result["elapsed_ms"],
            )
            metric = BY_ID.get(plan.metric_id)
            result.update(
                {
                    "kind": "analysis",
                    "plan": asdict(plan),
                    "metric": asdict(metric) if metric else None,
                    "dataset_sha256": snapshot["dataset_sha256"],
                    "snapshot": payload["snapshot"],
                    "traces": traces,
                    "total_elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
                    "verification": "Execution verified. Semantic correctness requires independent review or evaluation.",
                }
            )
            self.store.finish(identifier, "succeeded", result)
        except QueryError as error:
            trace("blocked", str(error))
            self.store.finish(
                identifier, "refused", {"code": error.code, "message": str(error), "traces": traces}
            )
        except ValueError as error:
            self.store.finish(
                identifier,
                "failed",
                {"code": "planner.error", "message": str(error), "traces": traces},
            )
        except Exception:
            self.store.finish(
                identifier,
                "failed",
                {
                    "code": "worker.error",
                    "message": "The worker failed; no successful result was recorded.",
                    "traces": traces,
                },
            )
