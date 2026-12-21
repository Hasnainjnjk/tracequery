import { useEffect, useState, type ReactNode } from "react";
import type { Catalog, Evaluation, Job, Overview, QueryResult } from "./types";

async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    const detail = await response
      .json()
      .catch(() => ({ detail: "Request failed." }));
    throw new Error(
      typeof detail.detail === "string"
        ? detail.detail
        : "The request was rejected. Check its fields.",
    );
  }
  return response.json();
}
function Icon({ name, size = 19 }: { name: string; size?: number }) {
  const paths: Record<string, ReactNode> = {
    arrow: <path d="M7 17 17 7M7 7h10v10" />,
    grid: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </>
    ),
    data: (
      <>
        <ellipse cx="12" cy="5" rx="8" ry="3" />
        <path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0" />
      </>
    ),
    flask: <path d="M8 3h8M10 3v7L4 20h16l-6-10V3M8 15h8" />,
    history: (
      <>
        <path d="M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v5l3 2" />
      </>
    ),
    shield: (
      <>
        <path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6z" />
        <path d="m8 12 3 3 5-6" />
      </>
    ),
    code: <path d="m8 6-6 6 6 6m8-12 6 6-6 6m-3-16-2 20" />,
    download: <path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5" />,
    check: <path d="m5 12 4 4L19 6" />,
    spark: (
      <>
        <path d="m12 3 2 6 7 3-7 2-2 7-3-7-6-2 6-3z" />
      </>
    ),
    copy: (
      <>
        <rect x="8" y="8" width="13" height="13" rx="2" />
        <path d="M16 8V3H3v13h5" />
      </>
    ),
    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name] || paths.grid}
    </svg>
  );
}
function Badge({
  children,
  tone = "green",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return <span className={"badge " + tone}>{children}</span>;
}
const pending = (job: Job | null) =>
  job?.status === "queued" || job?.status === "running";
const money = (n: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(n / 100);
function display(value: string | number | null, unit?: string) {
  if (value === null) return "No denominator";
  if (typeof value !== "number") return value;
  if (unit === "cents") return money(value);
  if (unit === "ratio") return (value * 100).toFixed(2) + "%";
  return value.toLocaleString("en-US", { maximumFractionDigits: 2 });
}
function download(job: Job) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(job, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = `tracequery-${job.id}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Results({ job }: { job: Job | null }) {
  const [tab, setTab] = useState("Result");
  const [copied, setCopied] = useState(false);
  const result =
    job?.result?.kind === "analysis" ? (job.result as QueryResult) : null;
  useEffect(() => {
    setTab("Result");
    setCopied(false);
  }, [job?.id]);
  if (!job)
    return (
      <div className="empty-result">
        <div className="empty-icon">
          <Icon name="spark" size={28} />
        </div>
        <h3>A clear answer starts with a clear metric.</h3>
        <p>
          Run a question to see results, the exact SQL, and the execution trace.
        </p>
        <div className="empty-steps">
          <span>01 · Resolve the metric</span>
          <span>02 · Guard the query</span>
          <span>03 · Keep the evidence</span>
        </div>
      </div>
    );
  if (pending(job))
    return (
      <div className="empty-result" aria-live="polite">
        <span className="spinner" />
        <h3>
          {job.status === "queued"
            ? "Queued for analysis"
            : "Building the evidence"}
        </h3>
        <p>
          The local worker is resolving the question and running a bounded
          query.
        </p>
      </div>
    );
  if (!result)
    return (
      <div
        className={
          "notice " + (job.status === "needs_clarification" ? "amber" : "")
        }
        role="status"
      >
        <Icon name="shield" size={24} />
        <h3>
          {job.status === "needs_clarification"
            ? "Let’s define the question."
            : job.status === "refused"
              ? "This request is outside the boundary."
              : "Analysis could not complete."}
        </h3>
        <p>{job.result?.message || "No successful result was recorded."}</p>
        {job.result?.code && <code>{job.result.code}</code>}
      </div>
    );
  const numeric = result.rows.filter(
    (row) => row.length >= 2 && typeof row[1] === "number",
  );
  const max = Math.max(1, ...numeric.map((row) => Math.abs(row[1] as number)));
  return (
    <>
      <div className="result-top">
        <div className="tabs">
          {["Result", "SQL", "Trace"].map((item) => (
            <button
              key={item}
              onClick={() => setTab(item)}
              className={tab === item ? "selected" : ""}
            >
              {item === "SQL" && <Icon name="code" size={15} />} {item}
            </button>
          ))}
        </div>
        <Badge>
          <Icon name="check" size={12} /> Execution verified
        </Badge>
      </div>
      <div className="result-body">
        {tab === "Result" && (
          <>
            <div className="result-heading">
              <div>
                <span className="eyebrow">
                  {result.metric ? "CATALOG METRIC" : "CUSTOM QUERY"}
                </span>
                <h3>{result.metric?.name || "Query results"}</h3>
              </div>
              <span className="mono muted">{result.elapsed_ms} ms</span>
            </div>
            {result.rows.length === 1 && result.columns.length === 1 ? (
              <div className="big-answer">
                {display(result.rows[0][0], result.metric?.unit)}
                <small>{result.columns[0].replaceAll("_", " ")}</small>
              </div>
            ) : numeric.length > 0 && result.metric?.chart === "bar" ? (
              <div className="chart" aria-label={result.metric.name}>
                {numeric.map((row, i) => (
                  <div className="bar-row" key={i}>
                    <span title={String(row[0])}>{String(row[0])}</span>
                    <div className="bar-track">
                      <div
                        className="bar-fill"
                        style={{
                          width: `${Math.max(1, (Math.abs(row[1] as number) / max) * 100)}%`,
                        }}
                      />
                    </div>
                    <strong>{display(row[1], result.metric?.unit)}</strong>
                  </div>
                ))}
              </div>
            ) : null}
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    {result.columns.map((name, i) => (
                      <th key={i}>{name.replaceAll("_", " ")}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.rows.map((row, i) => (
                    <tr key={i}>
                      {row.map((value, j) => (
                        <td key={j}>
                          {value === null ? <em>null</em> : String(value)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              {!result.rows.length && (
                <p className="no-rows">
                  The query returned no rows for this snapshot.
                </p>
              )}
            </div>
            <div className="result-foot">
              <span>
                {result.row_count} rows
                {result.truncated ? " · capped; result is incomplete" : ""} ·
                synthetic data
              </span>
              <button className="text-button" onClick={() => download(job)}>
                <Icon name="download" size={14} /> Export evidence
              </button>
            </div>
          </>
        )}
        {tab === "SQL" && (
          <>
            <div className="result-heading">
              <h3>The exact query, without a black box.</h3>
              <button
                className="text-button"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(result.sql);
                    setCopied(true);
                  } catch {
                    setCopied(false);
                  }
                }}
              >
                <Icon name="copy" size={15} />
                {copied ? "Copied" : "Copy SQL"}
              </button>
            </div>
            <pre className="sql-code">{result.sql}</pre>
            <h4>Database query plan</h4>
            <ul className="query-plan">
              {result.query_plan.map((line, i) => (
                <li key={i}>
                  <code>{line}</code>
                </li>
              ))}
            </ul>
          </>
        )}
        {tab === "Trace" && (
          <>
            <div className="result-heading">
              <h3>A trace you can inspect.</h3>
              <span className="mono muted">
                {result.total_elapsed_ms} ms total
              </span>
            </div>
            <div className="trace-list">
              {result.traces.map((trace, i) => (
                <div className="trace-item" key={i}>
                  <span className="trace-number">{i + 1}</span>
                  <div>
                    <h4>
                      {trace.stage}
                      <span className="mono">{trace.elapsed_ms} ms</span>
                    </h4>
                    <p>{trace.detail}</p>
                  </div>
                </div>
              ))}
            </div>
            <div className="fingerprint">
              <span className="eyebrow">
                DATABASE BYTE FINGERPRINT · SHA-256
              </span>
              <code>{result.snapshot_sha256}</code>
              <span className="eyebrow">
                SYNTHETIC SOURCE RECORDS · SHA-256
              </span>
              <code>{result.dataset_sha256}</code>
            </div>
            <p className="fine-print">
              Hashes identify content; they are not signatures.{" "}
              {result.verification}
            </p>
          </>
        )}
      </div>
    </>
  );
}

function Contract({ result }: { result: QueryResult | null }) {
  return (
    <aside className="contract card">
      <div className="panel-label">
        <Icon name="shield" size={17} />
        <span>THE ANALYTICS CONTRACT</span>
      </div>
      <h3>{result?.metric?.name || "A result should come with receipts."}</h3>
      <p>
        {result?.metric?.definition ||
          "Each catalog metric spells out its population, joins, and units before a query runs."}
      </p>
      <div className="contract-line">
        <span>Data access</span>
        <strong>Read-only</strong>
      </div>
      <div className="contract-line">
        <span>Result limit</span>
        <strong>{result?.policy.max_rows || 200} rows</strong>
      </div>
      <div className="contract-line">
        <span>Query time budget</span>
        <strong>{result?.policy.timeout_ms || 750} ms</strong>
      </div>
      <div className="contract-line">
        <span>Provider</span>
        <strong>
          {result?.plan.provider === "live-provider"
            ? result.plan.model
            : result?.plan.provider === "sql-editor"
              ? "SQL editor"
              : "Offline router"}
        </strong>
      </div>
      {result?.plan.tokens !== null && result?.plan.tokens !== undefined && (
        <div className="contract-line">
          <span>Reported tokens</span>
          <strong>{result.plan.tokens}</strong>
        </div>
      )}
      <div className="contract-note">
        <span className="dot" />
        <p>
          Execution checks verify the query boundary. They do not prove the
          business meaning is correct.
        </p>
      </div>
      <div className="scope-tags">
        {(result?.tables || ["orders", "payments", "refunds"]).map((name) => (
          <span key={name}>{name}</span>
        ))}
      </div>
    </aside>
  );
}

function EvaluationView({
  job,
  onRun,
  catalog,
}: {
  job: Job | null;
  onRun: (candidate?: { metric_id: string; sql: string }) => void;
  catalog: Catalog | null;
}) {
  const report =
    job?.result?.kind === "evaluation" ? (job.result as Evaluation) : null;
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<string | null>(null);
  const [metricId, setMetricId] = useState("monthly_net_revenue");
  const [candidateSql, setCandidateSql] = useState(
    catalog?.metrics[0]?.sql || "",
  );
  const chosen = report?.cases.find((item) => item.id === selected);
  return (
    <>
      <div className="page-title" data-evaluation-job={job?.id || ""}>
        <div>
          <span className="eyebrow">QUALITY LAB</span>
          <h1>Challenge the answer.</h1>
          <p>
            One correct-looking result is not enough. Test the same logic
            against counterexamples.
          </p>
        </div>
        <button
          className="primary"
          disabled={pending(job)}
          onClick={() => onRun()}
        >
          <Icon name="flask" />
          {pending(job) ? "Running suite…" : "Run counterexample suite"}
        </button>
      </div>
      <div className="evaluation-explainer">
        <Icon name="flask" size={25} />
        <div>
          <strong>SQL fixtures, not a model leaderboard.</strong>
          <p>
            A deliberately naive SQL baseline and a semantic candidate run
            across four seeded database variants. An independent Python oracle
            supplies the expected results. No live model accuracy is claimed.
          </p>
        </div>
      </div>
      <section className="composer card candidate-editor">
        <div className="composer-heading">
          <span className="question-icon">
            <Icon name="code" size={17} />
          </span>
          <h2>Validate your own query</h2>
        </div>
        <p>
          Paste generated or hand-written SQL. Compare it with the independent
          metric oracle on four snapshots using a different fixed seed.
        </p>
        <textarea
          className="sql-input"
          aria-label="Candidate SQL"
          value={candidateSql}
          onChange={(event) => setCandidateSql(event.target.value)}
          maxLength={8000}
        />
        <div className="composer-tools">
          <select
            aria-label="Candidate metric"
            value={metricId}
            onChange={(event) => {
              setMetricId(event.target.value);
              setCandidateSql(
                catalog?.metrics.find((item) => item.id === event.target.value)
                  ?.sql || "",
              );
            }}
          >
            {catalog?.metrics.map((metric) => (
              <option key={metric.id} value={metric.id}>
                {metric.name}
              </option>
            ))}
          </select>
          <button
            className="primary"
            disabled={pending(job) || !candidateSql.trim()}
            onClick={() => onRun({ metric_id: metricId, sql: candidateSql })}
          >
            Validate submitted SQL <Icon name="check" size={15} />
          </button>
        </div>
      </section>
      {!report ? (
        <div className="card empty-result">
          <div className="empty-icon">
            <Icon name="flask" size={28} />
          </div>
          <h3>
            {pending(job)
              ? "Running the counterexamples…"
              : "Find the errors a happy path misses."}
          </h3>
          <p>
            36 checks cover split payments, pending refunds, empty populations,
            and ordinary orders.
          </p>
          {job?.status === "failed" && (
            <p className="error-text">{job.result?.message}</p>
          )}
        </div>
      ) : (
        <>
          <p className="report-label">
            {report.label} · seed {report.seed}
          </p>
          <div className="evaluation-scores">
            {Object.entries(report.summaries).map(([name, value]) => (
              <div
                className={
                  "card score-card " +
                  (name === "semantic_candidate" ? "candidate" : "")
                }
                key={name}
              >
                <span className="eyebrow">
                  {name === "semantic_candidate" &&
                  report.source === "submitted_sql"
                    ? "submitted query"
                    : name.replaceAll("_", " ")}
                </span>
                <strong>
                  {(value.accuracy * 100).toFixed(1)}
                  <small>%</small>
                </strong>
                <p>
                  {value.passed} / {value.total} independent checks matched
                </p>
                <div className="score-track">
                  <span style={{ width: `${value.accuracy * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
          <div className="card">
            <div className="panel-heading">
              <div>
                <h3>Every case is inspectable.</h3>
                <span className="muted">
                  {report.elapsed_ms} ms · four synthetic snapshots
                </span>
              </div>
              <select
                aria-label="Filter evaluation cases"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
              >
                <option value="all">All snapshots</option>
                {report.snapshots.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Snapshot</th>
                    <th>Naive baseline</th>
                    <th>
                      {report.source === "submitted_sql"
                        ? "Submitted query"
                        : "Semantic candidate"}
                    </th>
                    <th>Inspect</th>
                  </tr>
                </thead>
                <tbody>
                  {report.cases
                    .filter(
                      (item) => filter === "all" || item.snapshot === filter,
                    )
                    .map((item) => (
                      <tr key={item.id}>
                        <td>{item.metric}</td>
                        <td>
                          <code>{item.snapshot}</code>
                        </td>
                        <td>
                          <Badge
                            tone={
                              item.naive_baseline.passed ? "green" : "amber"
                            }
                          >
                            {item.naive_baseline.passed
                              ? "Matched"
                              : "Mismatch"}
                          </Badge>
                        </td>
                        <td>
                          <Badge
                            tone={
                              item.semantic_candidate.passed ? "green" : "amber"
                            }
                          >
                            {item.semantic_candidate.passed
                              ? "Matched"
                              : "Mismatch"}
                          </Badge>
                        </td>
                        <td>
                          <button
                            className="text-button"
                            onClick={() =>
                              setSelected(selected === item.id ? null : item.id)
                            }
                          >
                            Details <Icon name="arrow" size={13} />
                          </button>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </div>
          {chosen && (
            <section className="card case-detail">
              <div className="panel-heading">
                <h3>
                  {chosen.metric} / {chosen.snapshot}
                </h3>
                <button
                  className="text-button"
                  onClick={() => setSelected(null)}
                >
                  Close
                </button>
              </div>
              <div className="case-columns">
                <div>
                  <h4>Independent Python oracle</h4>
                  <pre>{JSON.stringify(chosen.expected, null, 2)}</pre>
                  <h4>Naive result</h4>
                  <pre>
                    {JSON.stringify(chosen.naive_baseline.rows, null, 2)}
                  </pre>
                  <h4>Candidate result</h4>
                  <pre>
                    {JSON.stringify(chosen.semantic_candidate.rows, null, 2)}
                  </pre>
                  {chosen.semantic_candidate.error && (
                    <p>
                      Execution error:{" "}
                      <code>{chosen.semantic_candidate.error}</code>
                    </p>
                  )}
                </div>
                <div>
                  <h4>Naive SQL</h4>
                  <pre>{chosen.naive_baseline.sql}</pre>
                  <h4>Candidate SQL</h4>
                  <pre>{chosen.semantic_candidate.sql}</pre>
                </div>
              </div>
            </section>
          )}
        </>
      )}
    </>
  );
}

export default function App() {
  const [page, setPage] = useState("Analyze");
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [history, setHistory] = useState<Job[]>([]);
  const [question, setQuestion] = useState("What is net revenue by month?");
  const [snapshot, setSnapshot] = useState("standard");
  const [mode, setMode] = useState("offline");
  const [job, setJob] = useState<Job | null>(null);
  const [evaluation, setEvaluation] = useState<Job | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [editor, setEditor] = useState(false);
  const [sql, setSql] = useState(
    "SELECT status, COUNT(*) AS orders\nFROM orders\nGROUP BY status\nORDER BY status",
  );
  const [mobile, setMobile] = useState(false);
  async function refresh() {
    const [stats, jobs] = await Promise.all([
      api<Overview>("/overview"),
      api<Job[]>("/jobs"),
    ]);
    setOverview(stats);
    setHistory(jobs);
  }
  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api<Catalog>("/catalog"),
      api<Overview>("/overview"),
      api<Job[]>("/jobs"),
    ])
      .then(([a, b, c]) => {
        if (cancelled) return;
        setCatalog(a);
        setOverview(b);
        setHistory(c);
        const latest = c.find((item) => item.kind === "analysis");
        if (latest) setJob(latest);
        const lastEval = c.find((item) => item.kind === "evaluation");
        if (lastEval) setEvaluation(lastEval);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);
  useEffect(() => {
    if (!pending(job) && !pending(evaluation)) return;
    let disposed = false;
    const timer = setInterval(async () => {
      try {
        if (pending(job)) {
          const next = await api<Job>("/jobs/" + job!.id);
          if (!disposed) setJob(next);
        }
        if (pending(evaluation)) {
          const next = await api<Job>("/jobs/" + evaluation!.id);
          if (!disposed) setEvaluation(next);
        }
        if (!disposed) await refresh();
      } catch (e) {
        if (!disposed) setError((e as Error).message);
      }
    }, 450);
    return () => {
      disposed = true;
      clearInterval(timer);
    };
  }, [job?.id, job?.status, evaluation?.id, evaluation?.status]);
  async function run() {
    setError("");
    setSubmitting(true);
    try {
      const next = await api<Job>("/analyses", {
        question,
        mode,
        snapshot,
        ...(editor ? { sql } : {}),
        request_id: crypto.randomUUID(),
      });
      setJob(next);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  }
  async function evaluate(
    candidate: { metric_id: string; sql: string } | undefined = undefined,
  ) {
    setError("");
    try {
      setEvaluation(await api<Job>("/evaluations", candidate || {}));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const result =
    job?.result?.kind === "analysis" ? (job.result as QueryResult) : null;
  function nav(name: string) {
    setPage(name);
    setMobile(false);
    setError("");
  }
  return (
    <div className="app-shell">
      <aside className={"sidebar " + (mobile ? "open" : "")}>
        <a
          className="brand"
          href="#"
          onClick={(event) => {
            event.preventDefault();
            nav("Analyze");
          }}
        >
          <img src="/mark.svg" alt="" />
          <span>
            tracequery<span className="brand-dot">.</span>
          </span>
        </a>
        <div className="workspace-label">PERSONAL WORKSPACE</div>
        <div className="workspace-pill">
          <span className="workspace-avatar">N</span>
          <div>
            <strong>Northstar Commerce</strong>
            <small>Synthetic analytics workspace</small>
          </div>
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {[
            ["Analyze", "spark"],
            ["Metric catalog", "data"],
            ["Quality lab", "flask"],
            ["Run history", "history"],
          ].map(([name, icon]) => (
            <button
              className={page === name ? "active" : ""}
              key={name}
              onClick={() => nav(name)}
            >
              <Icon name={icon} />
              <span>{name}</span>
              {name === "Quality lab" && <small>36</small>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="boundary-card">
            <Icon name="shield" size={20} />
            <strong>Bounded by design.</strong>
            <p>
              Read-only queries. Explicit metrics. Evidence you can inspect.
            </p>
            <a href="/docs" target="_blank" rel="noreferrer">
              Explore the API <Icon name="arrow" size={14} />
            </a>
          </div>
          <div className="profile">
            <div className="profile-avatar">HK</div>
            <div>
              <strong>Hasnain Khan</strong>
              <small>Local portfolio demo</small>
            </div>
            <span className="online-dot" />
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div>
            <button
              className="mobile-menu"
              aria-label="Toggle navigation"
              onClick={() => setMobile(!mobile)}
            >
              <Icon name="menu" />
            </button>
            <span className="muted">Workspace</span>
            <span className="breadcrumb">/</span>
            <strong>{page}</strong>
          </div>
          <div>
            <span className="local-status">
              <span className="dot" />
              Local · synthetic data
            </span>
            <span className="top-version">v0.1</span>
          </div>
        </header>
        <main>
          {error && (
            <div className="error-banner" role="alert">
              {error}
              <button aria-label="Dismiss error" onClick={() => setError("")}>
                ×
              </button>
            </div>
          )}
          {page === "Analyze" && (
            <>
              <div className="page-title">
                <div>
                  <span className="eyebrow">ANALYTICS, WITH EVIDENCE</span>
                  <h1>Ask clearly. See the evidence.</h1>
                  <p>
                    Turn a business question into an answer you can actually
                    inspect.
                  </p>
                </div>
                <Badge tone="neutral">
                  <Icon name="shield" size={14} /> Read-only workspace
                </Badge>
              </div>
              <div className="stats-grid">
                <div className="stat">
                  <span>
                    <Icon name="data" />
                    Synthetic orders
                  </span>
                  <strong>
                    {overview?.counts.orders?.toLocaleString() || "—"}
                    <small>across 6 months</small>
                  </strong>
                </div>
                <div className="stat">
                  <span>
                    <Icon name="grid" />
                    Governed metrics
                  </span>
                  <strong>
                    {catalog?.metrics.length || "—"}
                    <small>explicit business definitions</small>
                  </strong>
                </div>
                <div className="stat">
                  <span>
                    <Icon name="clock" />
                    Completed analyses
                  </span>
                  <strong>
                    {overview?.completed ?? "—"}
                    <small>
                      {overview?.p50_query_ms !== null &&
                      overview?.p50_query_ms !== undefined
                        ? `${overview.p50_query_ms} ms median query`
                        : "Run your first question"}
                    </small>
                  </strong>
                </div>
              </div>
              <section className="composer card">
                <div className="composer-heading">
                  <span className="question-icon">
                    <Icon name="spark" size={17} />
                  </span>
                  <h2>What would you like to understand?</h2>
                  <button
                    className="text-button editor-toggle"
                    onClick={() => setEditor(!editor)}
                  >
                    <Icon name="code" size={15} />
                    {editor ? "Ask a question" : "SQL editor"}
                  </button>
                </div>
                {editor ? (
                  <textarea
                    aria-label="SQL query"
                    className="sql-input"
                    value={sql}
                    onChange={(event) => setSql(event.target.value)}
                    maxLength={8000}
                  />
                ) : (
                  <textarea
                    aria-label="Business question"
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    maxLength={1000}
                    onKeyDown={(event) => {
                      if (
                        event.key === "Enter" &&
                        (event.ctrlKey || event.metaKey)
                      )
                        void run();
                    }}
                  />
                )}
                <div className="composer-tools">
                  <div className="composer-selects">
                    <label>
                      <span>Snapshot</span>
                      <select
                        aria-label="Data snapshot"
                        value={snapshot}
                        onChange={(event) => setSnapshot(event.target.value)}
                      >
                        {(
                          catalog?.snapshots || [
                            { id: "standard", name: "Standard" },
                          ]
                        ).map((item) => (
                          <option value={item.id} key={item.id}>
                            {item.id}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <span>Planner</span>
                      <select
                        aria-label="Planner mode"
                        value={mode}
                        onChange={(event) => setMode(event.target.value)}
                      >
                        <option value="offline">Offline demo</option>
                        <option
                          disabled={!catalog?.live_available}
                          value="live"
                        >
                          Live provider
                          {!catalog?.live_available ? " · not configured" : ""}
                        </option>
                      </select>
                    </label>
                  </div>
                  <button
                    className="primary"
                    onClick={() => void run()}
                    disabled={
                      !catalog ||
                      submitting ||
                      pending(job) ||
                      (!editor && question.trim().length < 3)
                    }
                  >
                    {pending(job) || submitting ? "Working…" : "Run analysis"}
                    <Icon name="arrow" size={17} />
                  </button>
                </div>
                <div className="quick-questions">
                  <span>TRY A QUESTION</span>
                  {["top_products", "average_order_value", "refund_rate"].map(
                    (id) => {
                      const metric = catalog?.metrics.find(
                        (item) => item.id === id,
                      );
                      return (
                        metric && (
                          <button
                            key={id}
                            onClick={() => {
                              setQuestion(metric.question);
                              setEditor(false);
                            }}
                          >
                            {metric.name}
                            <span>↗</span>
                          </button>
                        )
                      );
                    },
                  )}
                </div>
                <p className="demo-note">
                  Offline demo routes nine catalog question types
                  deterministically. It does not call a language model.
                </p>
              </section>
              <div className="analysis-grid">
                <section
                  className="card result-card"
                  data-analysis-job={job?.id || ""}
                >
                  <Results job={job} />
                </section>
                <Contract result={result} />
              </div>
            </>
          )}
          {page === "Metric catalog" && (
            <>
              <div className="page-title">
                <div>
                  <span className="eyebrow">SEMANTIC LAYER</span>
                  <h1>Define it before you query it.</h1>
                  <p>
                    Nine explicit metrics. Six relational tables. No hidden
                    business rules.
                  </p>
                </div>
                <Badge tone="neutral">Synthetic USD · integer cents</Badge>
              </div>
              <div className="metric-grid">
                {catalog?.metrics.map((metric) => (
                  <article className="card metric-card" key={metric.id}>
                    <span className="metric-icon">
                      <Icon name={metric.chart === "bar" ? "grid" : "data"} />
                    </span>
                    <span className="eyebrow">{metric.unit}</span>
                    <h3>{metric.name}</h3>
                    <p>{metric.definition}</p>
                    <button
                      className="text-button"
                      onClick={() => {
                        setQuestion(metric.question);
                        setEditor(false);
                        nav("Analyze");
                      }}
                    >
                      Ask this question <Icon name="arrow" size={15} />
                    </button>
                  </article>
                ))}
              </div>
              <section className="card schema-card">
                <div className="panel-heading">
                  <h3>The data model</h3>
                  <span className="muted">
                    Synthetic records only · no personal identifiers
                  </span>
                </div>
                <div className="schema-grid">
                  {Object.entries(catalog?.tables || {}).map(
                    ([table, columns]) => (
                      <div key={table}>
                        <h4>
                          <Icon name="data" size={15} />
                          {table}
                        </h4>
                        {Object.entries(columns).map(([column, type]) => (
                          <p key={column}>
                            <code>{column}</code>
                            <small>{type}</small>
                          </p>
                        ))}
                      </div>
                    ),
                  )}
                </div>
                <ul className="relationships">
                  {catalog?.relationships.map((line) => (
                    <li key={line}>
                      <code>{line}</code>
                    </li>
                  ))}
                </ul>
              </section>
            </>
          )}
          {page === "Quality lab" && (
            <EvaluationView
              job={evaluation}
              catalog={catalog}
              onRun={(candidate) => void evaluate(candidate)}
            />
          )}
          {page === "Run history" && (
            <>
              <div className="page-title">
                <div>
                  <span className="eyebrow">DURABLE LOCAL LEDGER</span>
                  <h1>Nothing gets lost in the chat.</h1>
                  <p>
                    Inspect the exact request, snapshot, outcome, and evidence
                    from each run.
                  </p>
                </div>
                <button
                  className="secondary"
                  onClick={() =>
                    void refresh().catch((e) => setError(e.message))
                  }
                >
                  <Icon name="history" size={15} />
                  Refresh
                </button>
              </div>
              <div className="card">
                <div className="panel-heading">
                  <h3>Recent runs</h3>
                  <span className="muted">Showing up to 30 jobs</span>
                </div>
                <div className="data-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Question / run</th>
                        <th>Snapshot</th>
                        <th>Outcome</th>
                        <th>Created</th>
                        <th>Evidence</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.map((item) => (
                        <tr key={item.id}>
                          <td className="history-question">
                            <strong>
                              {item.payload.question ||
                                "Counterexample evaluation"}
                            </strong>
                            <small className="mono">
                              {item.id.slice(0, 8)}
                            </small>
                          </td>
                          <td>{item.payload.snapshot || "4 snapshots"}</td>
                          <td>
                            <Badge
                              tone={
                                item.status === "succeeded"
                                  ? "green"
                                  : item.status === "queued" ||
                                      item.status === "running"
                                    ? "neutral"
                                    : "amber"
                              }
                            >
                              {item.status.replaceAll("_", " ")}
                            </Badge>
                          </td>
                          <td>{new Date(item.created_at).toLocaleString()}</td>
                          <td>
                            <button
                              className="text-button"
                              onClick={() => {
                                if (item.kind === "evaluation") {
                                  setEvaluation(item);
                                  nav("Quality lab");
                                } else {
                                  setJob(item);
                                  setQuestion(
                                    item.payload.question || "Custom SQL",
                                  );
                                  nav("Analyze");
                                }
                              }}
                            >
                              Open <Icon name="arrow" size={13} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!history.length && (
                    <p className="no-rows">
                      Your first analysis will appear here.
                    </p>
                  )}
                </div>
              </div>
            </>
          )}
          <footer>
            <span>
              TraceQuery <b>·</b> built for answers that can be inspected.
            </span>
            <span>
              Single-user demonstration · not a production authorization system
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}
