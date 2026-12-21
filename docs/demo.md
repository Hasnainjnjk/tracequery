# A five-minute technical walkthrough

1. Start the app and ask **How much revenue did we make?** in offline mode.
   Explain why clarification is preferable to silently choosing a definition.
2. Ask **What is net revenue by month?** Inspect the chart and raw integer-cent table.
3. Open **SQL**. Explain why captured payments and settled refunds are aggregated
   separately before their order-level join.
4. Open **Trace**. Show measured query time, catalog tables, read-only limits,
   database byte hash and synthetic source-record hash. Explain why those facts
   are not a semantic correctness proof.
5. Open **Quality lab**, run the suite, and inspect a failing naive baseline case.
   Show the independently computed expected result and the two SQL queries.
   Then select gross sales in the submitted-query form and validate `SELECT 0`:
   it matches the no-sales case and fails the three nonempty cases.
6. Use the SQL editor to submit `DELETE FROM orders`. The result should be refused.
   Show the regression tests that also check database authorization independently.
7. Open history. Reopen a prior result and export the JSON evidence.

## Explain your decisions

- Why one bounded workflow instead of a many-agent architecture?
- Why integer cents, and why does a split payment require cent conservation?
- Why isn't `AVG(item_total)` the average order value?
- What does the independent oracle protect against? What can it still miss?
- Which controls are enforced by the database rather than trusted to the model?
- What happens after a server crash? Why is this not a distributed task queue?
- Which additional controls are required before public or multi-user deployment?

## Truthful résumé wording

Use only after you have run the project and can explain its design:

> Built TraceQuery, a FastAPI/React analytics workbench with a semantic SQL catalog,
> read-only execution policies, a persistent asynchronous job ledger, and a 36-case
> synthetic counterexample evaluation checked by an independent Python oracle.

Do not describe the deterministic fixture score as model accuracy or claim public
production deployment, customer usage, financial impact or scale that was not measured.
