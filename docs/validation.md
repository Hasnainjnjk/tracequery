# Validation record

Local verification used Python 3.12 on Windows and Node 24. These observations
refer to this implementation, not real-world model performance or production scale.

| Check | Observed result |
| --- | --- |
| Backend tests | 90 passed |
| Backend statement coverage | 96% with pytest-cov; frontend coverage is not included |
| Ruff lint and format | Passed |
| TypeScript check and Vite production build | Passed |
| Frontend formatting | Passed |
| Deterministic catalog evaluation | 36/36 candidate cases; 21/36 deliberately naive baseline cases |
| Submitted SQL validation | Correct query passes four fresh-seed cases; a constant zero matches only the no-sales gross-sales case |
| Real Chromium workflow | Chart, SQL, trace, JSON download, clarification, write refusal, evaluation details, custom query, catalog and history passed |
| Mobile browser layout | 390-pixel viewport; navigation works and the page has no horizontal overflow |
| Browser diagnostics | No application JavaScript errors or external network requests during the tested workflow |
| Docker build and browser smoke | Built and exercised the full application in a Linux container running as `appuser` |
| Tracked-source disclosure scan | No text disclosure findings; three generated synthetic screenshots reviewed visually |

The browser test binds assertions to the newly submitted job ID, so a previous
successful result in persistent history cannot satisfy a new run's checks.
Screenshots in this repository were captured from the running application.

The optional live provider is tested with mocked HTTP responses. No paid model
call or live model accuracy experiment was performed. The Docker check is separate
from the configured GitHub matrix; inspect Actions for results on the exact commit.

Reproduce the checks using [CONTRIBUTING](../CONTRIBUTING.md), the README and
`tools/browser_smoke.py`. Timing figures are environment-dependent and are not
presented as throughput benchmarks or service-level guarantees.
