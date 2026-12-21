# Research and project selection

## Recommendation

Build a visible, evidence-first business analytics product for Applied AI / ML
engineering roles. TraceQuery combines Python APIs, relational data modeling,
bounded model integration, a semantic layer, observable execution, and independent
evaluation in one inspectable application.

This direction complements an existing benchmark-package toolkit and assessment
review workbench. It demonstrates an application that consumes data and produces
business answers, rather than another package auditor. The design is original;
no employer tooling, private task records, or source code from the projects below
is included.

## Primary evidence

1. **Engineering quality is an interview signal.** OpenAI's interview guide names
   design, code quality, performance, testing and communication as engineering
   assessment criteria. This informs the emphasis on runnable code, tests and
   explicit design tradeoffs, not a claim that one project guarantees employment.
   [OpenAI interview guide](https://openai.com/interview-guide/).

2. **Applied AI needs complete applications.** Anthropic's Commercial Applied AI
   Engineer role describes shipping implementations, evaluation suites, architecture
   decisions and working Python/TypeScript code. It is an example of the skill mix,
   not a location/eligibility recommendation for a specific vacancy.
   [Applied AI Engineer, Commercial](https://job-boards.greenhouse.io/anthropic/jobs/5483945008).

3. **Choose the simplest workflow that solves the problem.** Anthropic distinguishes
   predefined workflows from model-directed agents and discusses the cost/latency
   tradeoff of more autonomy. TraceQuery is intentionally a bounded workflow:
   resolve a metric, validate a plan, execute within policy, preserve the evidence.
   [Building effective agents](https://www.anthropic.com/research/building-effective-agents).

4. **Text-to-SQL alone is not a differentiation.** WrenAI already provides governed
   natural-language analytics with a semantic context layer and many connectors.
   Vanna's repository describes SQL generation with user-aware permissions; that
   repository was archived when inspected. TraceQuery is a smaller educational
   implementation, not a claim to replace those systems.
   [WrenAI](https://github.com/Canner/WrenAI), [Vanna](https://github.com/vanna-ai/vanna).

5. **One successful execution does not establish query semantics.** Research on
   distilled test suites motivates checking SQL behavior on multiple database
   instances. TraceQuery implements its own small, hand-designed counterexample
   suite and independent Python aggregations. It does not reproduce that paper's
   metric or claim results on Spider.
   [Semantic Evaluation for Text-to-SQL with Distilled Test Suites](https://arxiv.org/abs/2010.02840),
   [official evaluation implementation](https://github.com/taoyds/test-suite-sql-eval).

6. **Real analytics requires understanding schemas and workflows.** Spider 2.0
   evaluates enterprise database workflows with schema and dialect complexity.
   This motivates the visible data model and metric definitions, while the local
   six-table demo remains much smaller and is not a Spider benchmark submission.
   [Spider 2.0 project](https://spider2-sql.github.io/).

7. **Schema contracts and content tests solve different problems.** dbt's
   documentation distinguishes model shape from assertions about data contents.
   TraceQuery similarly separates catalog/SQL validation from independent result
   checks. It does not depend on or reimplement dbt.
   [dbt model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts),
   [dbt data tests](https://docs.getdbt.com/docs/build/data-tests).

## Options considered

| Direction | Fit | Decision |
| --- | --- | --- |
| Another résumé/document chatbot | Demonstrates API integration and retrieval, but overlaps existing chatbot/RAG work. | Do not prioritize. |
| Another evaluation dashboard | Strong experience match, but overlaps existing QC/review projects. | Keep evaluation as an internal capability. |
| Model training and drift service | Strong option for an MLOps-focused portfolio; needs an honest labeled dataset and operational monitoring story. | A useful later project. |
| Evidence-first SQL analytics application | Combines SQL, backend, data quality and evaluation; produces a concrete, explainable user workflow. | Chosen flagship. |

## What makes this worth reviewing

- A working browser interface over an actual API and database, not screenshots of mock data.
- Captured payment/refund aggregation at the right grain, so fanout does not inflate cash.
- Independent expected results, alternate-query acceptance, and empty-population cases.
- Defense in depth: AST validation, table allowlist, SQLite authorizer, read-only connection,
  instruction/time budgets, finite result checks and row caps.
- A persisted job lifecycle, atomic idempotency/claims, bounded concurrency and restart handling.
- Optional provider integration whose offline/live modes and token reporting are explicit.
- Clear boundaries: local single-user demo, no production authorization claims, no invented
  live model accuracy, no assumed financial-accounting semantics.

## Publishing and portfolio presentation

The strongest demonstration is a short walkthrough: ask an ambiguous revenue
question, clarify it, inspect the SQL and trace, then show a naive query failing a
counterexample. Explain what the policy enforces and what it cannot prove.

An employer should be able to clone the project, run it, reproduce the fixture
evaluation, and inspect failure tests. Public visibility, a real screenshot and
clear setup instructions help discovery; private repositories need explicit sharing.
Project size and technology count alone do not establish engineering skill.
