export type Metric = {
  id: string;
  name: string;
  definition: string;
  question: string;
  sql: string;
  unit: string;
  chart: string;
};
export type Catalog = {
  metrics: Metric[];
  tables: Record<string, Record<string, string>>;
  relationships: string[];
  conventions: string[];
  snapshots: { id: string; name: string }[];
  live_available: boolean;
};
export type Trace = { stage: string; detail: string; elapsed_ms: number };
export type Plan = {
  provider: string;
  model: string | null;
  tokens: number | null;
  message: string;
  metric_id: string | null;
};
export type QueryResult = {
  kind: "analysis";
  columns: string[];
  rows: (string | number | null)[][];
  row_count: number;
  truncated: boolean;
  elapsed_ms: number;
  total_elapsed_ms: number;
  sql: string;
  tables: string[];
  query_plan: string[];
  snapshot_sha256: string;
  dataset_sha256: string;
  snapshot: string;
  metric: Metric | null;
  plan: Plan;
  traces: Trace[];
  verification: string;
  policy: { max_rows: number; timeout_ms: number; max_operations: number };
};
export type Outcome = {
  error?: string;
  passed: boolean;
  rows: unknown[][];
  sql: string;
  elapsed_ms: number;
};
export type Evaluation = {
  source: "submitted_sql" | "catalog_fixture";
  seed: number;
  kind: "evaluation";
  label: string;
  oracle: string;
  elapsed_ms: number;
  snapshots: string[];
  summaries: Record<
    string,
    { passed: number; total: number; accuracy: number }
  >;
  cases: {
    id: string;
    metric: string;
    metric_id: string;
    snapshot: string;
    expected: unknown[][];
    naive_baseline: Outcome;
    semantic_candidate: Outcome;
  }[];
};
export type Failure = {
  kind?: undefined;
  message?: string;
  code?: string;
  plan?: Plan;
  traces?: Trace[];
};
export type Job = {
  id: string;
  kind: string;
  status: string;
  payload: {
    question?: string;
    snapshot?: string;
    mode?: string;
    sql?: string;
  };
  result:
    | ((QueryResult | Evaluation | Failure) & {
        message?: string;
        code?: string;
      })
    | null;
  created_at: string;
  finished_at: string | null;
};
export type Overview = {
  analyses: number;
  completed: number;
  refused: number;
  active: number;
  p50_query_ms: number | null;
  counts: Record<string, number>;
  history_window: number;
};
