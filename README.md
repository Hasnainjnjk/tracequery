# TraceQuery

**Ask a business question. Inspect the SQL, metric definition, and execution evidence.**

A local, single-user analytics workbench built with FastAPI, React, TypeScript,
SQLite and SQLGlot. It combines a semantic metric catalog, guarded query execution,
a durable local job ledger, and counterexample-based SQL evaluation.

Every record is synthetic. Offline mode is an explicitly deterministic metric
router, not a language model. Optional live mode calls a configured OpenAI-compatible
provider; no external model is called by default.

![Actual TraceQuery workspace](docs/preview.png)

## What works

| Capability | Implementation |
| --- | --- |
| Ask a question | Nine documented offline metric routes; clarification for ambiguous revenue and unsupported time filters. |
| Optional live planning | Server-side OpenAI-compatible provider, bounded output, explicit model/token reporting; no API key needed for the demo. |
| Inspect answers | Charts, raw rows, exact SQL, query plan, stage trace, measured latency and snapshot fingerprints. |
| Enforce a query boundary | AST validation, database authorizer, read-only connection, table/function allowlists, row and instruction/time limits. |
| Preserve runs | SQLite ledger, atomic idempotency and worker claims, bounded local queue and restart recovery. |
| Challenge semantics | 36 synthetic metric/snapshot cases checked by independent Python aggregations; inspect naive/candidate differences. |
| Validate a generated query | Paste SQL for a declared metric and evaluate it on four fresh-seed snapshots, with policy errors preserved. |
| Explore the domain | Visible metric definitions, tables and relationships; SQL editor and downloadable JSON evidence. |

This is a single-user portfolio implementation, not an authenticated enterprise
data service. The fixture comparison is not live model accuracy. See the documented
boundaries before making claims about deployment or model quality.

## Start locally

Python 3.11+ and Node 24 are required. From this repository:

```sh
python -m venv .venv
# Activate the environment: .venv\Scripts\Activate.ps1 on Windows,
# or source .venv/bin/activate on macOS/Linux.
python -m pip install -e '.[dev]'
cd frontend
npm ci
npm run build
cd ..
tracequery serve
```

Open http://127.0.0.1:8000. API documentation: http://127.0.0.1:8000/docs.
Run these commands from the repository root so `frontend/dist` is found. An
explicit `TRACEQUERY_WEB_DIR` can select another built asset directory.

```sh
python -m pytest
tracequery evaluate --output .local/evaluation.json
```

For browser checks, install the optional dependency and Chromium, start the server
on port 8765, then run the smoke tool in another terminal:

```sh
python -m pip install -e '.[browser]'
python -m playwright install chromium
tracequery serve --port 8765
# Second terminal, same virtual environment:
python tools/browser_smoke.py
```

## Optional live model

Set `TRACEQUERY_PROVIDER_URL` to an OpenAI-compatible API base URL (ending in `/v1`),
`TRACEQUERY_MODEL` to a model you can access, and `TRACEQUERY_API_KEY` if required.
Restart the server and explicitly select **Live provider** in the workspace.
HTTPS is required except for loopback HTTP model servers. `.env.example` documents
the variables; `.env` files are not loaded automatically. No API key is included.
The planner sends the question and catalog, not database rows. Live quality has
not been measured; provider behavior is tested with mocked HTTP responses.

## Container option

```sh
docker compose up --build
```

The container runs as a non-root user. Compose exposes only the loopback interface
and stores local state in a named volume. This does not add authentication or
make public multi-user deployment safe.

## Explore and explain

- [Five-minute walkthrough and interview discussion](docs/demo.md)
- [Why this project, with primary research sources](docs/research.md)
- [Architecture and tradeoffs](docs/architecture.md)
- [What the evaluation measures](docs/evaluation.md)
- [Observed validation results](docs/validation.md)
- [Security and deployment boundaries](SECURITY.md)

The GitHub workflow is configured for backend checks on Python 3.11–3.13 on
Ubuntu and Windows, plus a Chromium integration test. Check the workflow result
for the exact commit; configuration is not proof that hosted CI has run.

See [architecture](docs/architecture.md), [research and project selection](docs/research.md),
[evaluation](docs/evaluation.md), and [security boundaries](SECURITY.md).

## License

MIT. Original implementation and synthetic examples; no employer data or task exports.
