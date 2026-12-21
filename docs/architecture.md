# Architecture and engineering decisions

```mermaid
flowchart LR
    U[React / TypeScript workspace] --> API[FastAPI API]
    API --> L[(SQLite job ledger)]
    L --> W[Bounded two-thread worker]
    W --> P[Offline router or optional live planner]
    P --> C[Semantic catalog]
    P --> G[SQLGlot AST validation]
    G --> A[SQLite authorizer and budgets]
    A --> S[(Read-only synthetic snapshot)]
    A --> E[Rows, SQL, trace and fingerprints]
    E --> L
    W --> T[Counterexample evaluation]
    T --> O[Independent Python oracle]
```

## Why this stack

FastAPI provides a typed JSON API and OpenAPI documentation. React/TypeScript
implements the workspace without coupling the domain logic to a UI framework.
The Vite build is served by FastAPI so the installed local demo has one origin.
SQLite keeps onboarding small and makes database-level authorization inspectable.
SQLGlot parses queries before SQLite sees them. No cloud account or model key is
required for the offline demonstration.

This is intentionally one bounded workflow rather than several autonomous agents.
An LLM can propose a plan in live mode, but it cannot change the SQL guard or write
to the snapshot. It never receives row data from the database through the planner
API. The question and public catalog are sent to the configured provider.

## Data and semantic layer

Six tables represent customers, products, orders, items, payments and refunds.
The data is generated from a fixed seed, with no names, emails, real purchases or
imported employer records. Four snapshots expose ordinary data, split payments,
pending refunds and no eligible sales. Snapshot filenames incorporate a hash of
the source records; analysis evidence also captures the actual database byte hash.

The catalog defines nine metrics, their SQL, units and example questions. Money
is stored as integer cents. Net revenue here is a cash proxy: captured payments
less settled refunds for paid/completed orders, attributed to the order month.
It is not GAAP/IFRS revenue recognition. Item, payment and refund sums are aggregated
at the proper grain before being joined.

## Query boundary

1. Parse one SQLite SELECT/UNION; reject writes, recursion, external catalogs,
   table-valued functions and excessive AST size.
2. Open the snapshot in URI read-only mode and enable query-only.
3. Apply a default-deny authorizer allowing known tables/columns and a small
   list of scalar/aggregate functions. Database writes and extension loading
   remain denied independently of AST interpretation.
4. Enforce a progress-handler operation/time budget and SQLite value/expression limits.
5. Fetch a bounded row count plus one to detect truncation; reject binary and
   non-finite values; discard the result if snapshot bytes changed during execution.

This is defense in depth inside the process, not an operating-system sandbox.
Neither successful execution nor a content hash proves business correctness.
See [security](../SECURITY.md) for deployment boundaries.

## Jobs, idempotency and recovery

The API commits a queued job before submitting it to a two-thread executor. A
worker claims it with a conditional SQL update; only one claim can succeed.
An optional request ID is bound to a canonical payload hash. Reusing it for the
same request returns the original job; changing the payload returns a conflict.
A transaction limits queued/running jobs to 20. Connections are short-lived and
the ledger uses WAL mode.

On startup, interrupted running jobs become failed instead of falsely succeeding.
Queued jobs are resubmitted. This is a single-process local queue: do not start
multiple Uvicorn workers against the same ledger. A production version would
need a shared broker, leases/heartbeats, authenticated identities, access policy,
retention, monitoring and deployment-specific isolation.

States: `queued -> running -> succeeded | needs_clarification | refused | failed`.
No external remediation or irreversible actions exist, so recovery cannot repeat
an email, payment or other external write.

## Persistence and observability

Each analysis retains its request, snapshot, plan source, SQL, result rows, query
plan, measured query/workflow time, policy settings, stage trace and fingerprints.
History and dashboard counters are computed from the ledger, not invented UI values.
Counters cover the latest 1,000 jobs and the UI labels that window in the API.

## Deliberate limits

- SQLite only, a six-table synthetic domain and nine offline routing patterns.
- No arbitrary CSV uploads, external database connectors, private data ingestion,
  user accounts, distributed workers or enterprise RBAC.
- Live SQL remains a model proposal; a known metric ID does not prove equivalent SQL.
- The evaluator compares row multisets, preserving duplicate counts and nulls,
  while ignoring ordering and column aliases. It uses explicit numeric tolerance.
- Four hand-designed snapshots do not prove equivalence on every possible database.
- Provider integration is tested with HTTP mocks; live quality requires a separately
  configured model and an explicitly measured experiment.
