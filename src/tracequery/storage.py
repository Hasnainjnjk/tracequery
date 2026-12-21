"""A bounded local job ledger with atomic claims, idempotency, and restart recovery."""

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


class StoreError(ValueError):
    pass


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                "CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL, payload_hash TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, result TEXT, created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT)"
            )
            con.execute("CREATE INDEX IF NOT EXISTS ix_jobs_created ON jobs(created_at DESC)")

    @contextmanager
    def connection(self):
        con = sqlite3.connect(self.path, timeout=5)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    def create(self, kind, payload, request_id=None):
        request_id = request_id or str(uuid.uuid4())
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256((kind + encoded).encode()).hexdigest()
        with self.connection() as con:
            con.execute("BEGIN IMMEDIATE")
            old = con.execute("SELECT * FROM jobs WHERE request_id=?", (request_id,)).fetchone()
            if old:
                if old["payload_hash"] != digest:
                    raise StoreError("Request ID already belongs to a different payload.")
                return old["id"], False
            if (
                con.execute(
                    "SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')"
                ).fetchone()[0]
                >= 20
            ):
                raise StoreError("The local work queue is full; wait for current jobs to finish.")
            identifier = str(uuid.uuid4())
            con.execute(
                "INSERT INTO jobs(id,request_id,payload_hash,kind,status,payload,created_at) VALUES (?,?,?,?,'queued',?,?)",
                (identifier, request_id, digest, kind, encoded, now()),
            )
            return identifier, True

    def claim(self, identifier):
        with self.connection() as con:
            return (
                con.execute(
                    "UPDATE jobs SET status='running',started_at=? WHERE id=? AND status='queued'",
                    (now(), identifier),
                ).rowcount
                == 1
            )

    def finish(self, identifier, status, result):
        with self.connection() as con:
            con.execute(
                "UPDATE jobs SET status=?,result=?,finished_at=? WHERE id=? AND status='running'",
                (status, json.dumps(result, allow_nan=False), now(), identifier),
            )

    def get(self, identifier):
        with self.connection() as con:
            row = con.execute("SELECT * FROM jobs WHERE id=?", (identifier,)).fetchone()
        if not row:
            return None
        return {
            key: (json.loads(row[key]) if row[key] and key in {"payload", "result"} else row[key])
            for key in row.keys()
            if key not in {"payload_hash", "request_id"}
        }

    def list(self, limit=30):
        with self.connection() as con:
            ids = [
                row[0]
                for row in con.execute(
                    "SELECT id FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
                )
            ]
        return [self.get(identifier) for identifier in ids]

    def recover(self):
        with self.connection() as con:
            con.execute(
                "UPDATE jobs SET status='failed',finished_at=?,result=? WHERE status='running'",
                (
                    now(),
                    json.dumps(
                        {
                            "code": "worker.interrupted",
                            "message": "Process stopped during execution. Submit a new request; no success is assumed.",
                        }
                    ),
                ),
            )
            return [row[0] for row in con.execute("SELECT id FROM jobs WHERE status='queued'")]
