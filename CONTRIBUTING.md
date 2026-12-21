# Contributing

Use fabricated records and public-source references only. Keep the distinction
between execution safety, semantic correctness and model quality explicit.

```sh
python -m pip install -e '.[dev]'
ruff check src tests
ruff format --check src tests
python -m pytest --cov=tracequery
cd frontend
npm ci
npm run build
npm exec prettier -- --check src index.html vite.config.ts tsconfig.json package.json
```

Add a regression test when changing metric semantics, query policies or job
lifecycle behavior. Expected semantic results belong in the independent Python
oracle, not a copy of the candidate SQL. Preserve passing alternate queries.
Update architecture/evaluation documentation when limits or claims change.
