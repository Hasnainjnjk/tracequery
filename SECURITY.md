# Security boundaries

TraceQuery is a **local, single-user demonstration using synthetic data**. It does
not implement authentication, tenant isolation, a permissioned warehouse gateway
or an operating-system sandbox. Default binding is `127.0.0.1`.

Do not expose this service directly to the internet or connect it to private data.
A deployment beyond a local demo requires an authentication/access-control layer,
rate limits, authenticated ownership of job history, transport security and a
deployment-specific threat model. An API origin check is not authentication.

SQL is restricted by an AST gate, an independent SQLite authorizer, a read-only
connection, catalog/function allowlists, query budgets and result caps. These
controls reduce this demo's query surface; they do not prove the absence of every
parser/SQLite/resource-exhaustion risk. The progress callback is not a hard
process-level wall-clock timeout. Review SQLite and dependency updates.

The ledger contains prompts, queries and results. It is not encrypted and has no
retention job. Use synthetic content. Other local programs with filesystem access
can modify the ledger/snapshots. Byte fingerprints detect some changes but do
not authenticate the source or protect against a hostile same-user process.

Only explicitly selected live mode calls the configured model endpoint. It sends
the user question and catalog, not result rows or database files. Endpoint/key
configuration is server-side; keys are not written to the ledger. HTTPS is required
except for explicitly configured loopback HTTP model servers. No redirects or
environment proxy inheritance are enabled in the default HTTP client.

Exported evidence contains user inputs and must be reviewed before sharing. Never
commit `.env`, API keys, local databases, private questions or real row exports.
Report vulnerabilities privately with fabricated reproductions rather than posting
secrets or private data in public issues.
