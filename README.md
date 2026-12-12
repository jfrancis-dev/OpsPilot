# OpsPilot

OpsPilot is a local, simulated incident investigation environment. Its first runnable example lets you inspect the metrics and logs behind a checkout timeout. The planned agent will choose its next diagnostic from the evidence, produce a cited assessment, and request a human decision before changing simulated state.

## Try the diagnostics

Use Python 3.11 or newer. From the repository root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements-dev.txt
'{"service":"checkout"}' | .\.venv\Scripts\python -m backend.diagnostics checkout-latency get_service_metrics
'{"service":"checkout","query":"acquire"}' | .\.venv\Scripts\python -m backend.diagnostics checkout-latency search_logs
.\.venv\Scripts\python -m pytest -q
```

On macOS or Linux use `.venv/bin/python` for the virtual environment interpreter. The fixture queries and tests run offline after dependency installation. No API key is needed.

## Example investigation

The checkout alert reports intermittent 503 responses. At 14:05 UTC the pool has 40 active connections against a configured maximum of 40, and 18 requests are waiting. The application logs a connection acquisition timeout just after that sample. Together those observations support pool exhaustion as the immediate cause. They leave open why connections stayed busy. Inspect the stable IDs in the JSON output to trace each observation back to the fixture.

## Delivery status

| Component | Status |
| --- | --- |
| Synthetic scenario catalog, typed log and metric tools, CLI, offline contract tests | Session 1 |
| FastAPI, SQLite, single-agent loop, deterministic and live provider adapters, human approval | Planned for Session 2 |
| React dashboard, comparative evaluation, Compose and CI | Planned for Session 3 |

The [architecture](docs/ARCHITECTURE.md) describes how provider decisions and application controls fit together. The [evaluation design](docs/EVALUATION.md) defines how to measure evidence attribution, uncertainty and diagnostic cost. All observations are synthetic. The [security model](docs/SECURITY.md) covers data boundaries and simulated actions. See the [implementation checkpoints](docs/IMPLEMENTATION_PLAN.md) for the roadmap and current verification results.
