# Evaluation that can be reproduced

```sh
tracequery evaluate --output .local/evaluation.json
python -m pytest --cov=tracequery --cov-report=term-missing
```

## What the fixture comparison means

The suite evaluates nine metric queries on four independently generated snapshots:
36 metric/snapshot cases. Expected results come from Python aggregation over the
original records; the oracle does not execute SQL or import the candidate query.

The **naive baseline** is a deliberately flawed set of SQL queries. It makes
common mistakes such as averaging item values instead of orders, counting all
customers as repeat customers, and joining refunds directly to payments without
respecting settled status or row fanout. Metrics without an injected mistake use
the correct SQL in both cohorts.

The **semantic candidate** uses the catalog queries. Its score is the fraction
of metric/snapshot cases matching the independent oracle. This is a software
regression and educational comparison, not an LLM benchmark, training result,
prediction of future performance, or independent audit of an AI model.

## Comparison rules

- Rows are compared as a multiset: ordering and column aliases are ignored.
- Duplicate row counts matter. Missing and extra rows fail.
- Null remains different from zero, including zero-denominator rates.
- Numeric tolerance: relative `1e-10`, absolute `1e-7`.
- Query failures and truncated results cannot count as matches.
- A SQL query with different text can pass if its result has the same semantics
  on these cases. There is no exact-string SQL matching.

The top-products query includes deterministic tie-breaking as part of its metric
definition. Its selected top five must match the oracle even though result-row
order is not graded. No public research benchmark score is claimed.

## Evaluate a submitted query

In **Quality lab**, select the intended metric, paste SQL and choose **Validate
submitted SQL**. The API accepts `POST /api/evaluations` with
`{"metric_id":"gross_sales","sql":"SELECT ..."}`. An empty object runs the
complete catalog demonstration instead.

Submitted SQL runs on all four variants using seed 53 instead of the catalog
demonstration's seed 41. The metric definition and independent oracle stay fixed;
the candidate cannot redefine either. Policy/parse/budget failures count as
non-matches with an error code, not successful empty results. A zero constant for
gross sales matches the no-sales case and fails the other three, which the UI
and API regression tests exercise.

These fixed synthetic checks are useful diagnostics, not proof of equivalence on
all data, a hidden benchmark, or a statistically representative model accuracy
estimate. Review the query's reasoning and expand test data for a real workload.

## Regressions covered by automated tests

Metric correctness across all snapshots; payment/refund cent conservation;
deterministic data; write/DDL/catalog/function denial; authorizer enforcement
independent of AST validation; instruction-budget interruption; truncation;
non-finite results; alternate query acceptance; duplicate/null comparison;
offline/live labeling; malformed provider responses; idempotency, concurrent claims,
queue limits, restart recovery; API validation, origin and body-size checks;
clarification/refusal states; and the end-to-end worker/evaluation API.

## Measuring a live model later

Configure a provider and record its exact model, prompt, catalog, dataset hashes,
questions and sampling settings. Grade generated SQL against independent expected
results across multiple fresh held-out data variants. Keep infrastructure errors
separate from wrong answers, record latency/tokens, and repeat enough runs to
report uncertainty. Do not reuse the fixture score as a live model score.

The live integration currently supports interactive proposals; an automated live
model leaderboard and statistical inference are future work, not implemented features.
