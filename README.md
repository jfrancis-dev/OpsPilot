# OpsPilot

OpsPilot investigates five synthetic incidents through a local API. A single agent chooses diagnostics, cites the observations behind its assessment and can propose a simulated release rollback. SQLite keeps the report, evidence, event history and operator decision across restarts.

## Run the investigation API

From the repository root on Windows, install the dependencies and launch one worker. Enter a local demo token at the prompt to enable approval decisions. Investigations themselves run without credentials in the default mock mode.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements-dev.txt
$env:OPSPILOT_OPERATOR_TOKEN = .\.venv\Scripts\python -c "import getpass; print(getpass.getpass('Choose local operator token: '))"
.\.venv\Scripts\python -m uvicorn backend.api:create_app --factory --host 127.0.0.1 --port 8000
```

In a second terminal, run the example below and enter the same token. It submits the search incident, polls progress, reads the cited report and approves the simulated rollback of `search-4.8`. IDs and timestamps are generated for each run. Inspect the [recorded HTTP exchange](docs/examples/session2.json) or explore the [local API](http://127.0.0.1:8000/docs).

```powershell
.\.venv\Scripts\python docs/examples/session2.py
```

On macOS or Linux use `.venv/bin/python`. The default database is `.opspilot/runs.sqlite3`. Set `OPSPILOT_DB` to select another file. The whole mock flow runs offline after dependency installation.

## Try the diagnostics

Use Python 3.11 or newer and the virtual environment above.

```powershell
'{"service":"checkout"}' | .\.venv\Scripts\python -m backend.diagnostics checkout-latency get_service_metrics
'{"service":"checkout","query":"acquire"}' | .\.venv\Scripts\python -m backend.diagnostics checkout-latency search_logs
.\.venv\Scripts\python -m pytest -q
```

## Example investigation

The checkout alert reports intermittent 503 responses. At 14:05 UTC the pool has 40 active connections against a configured maximum of 40, and 18 requests are waiting. The application logs a connection acquisition timeout just after that sample. Together those observations support pool exhaustion as the immediate cause. They leave open why connections stayed busy. Inspect the stable IDs in the JSON output to trace each observation back to the fixture.

## Delivery status

| Component | Status |
| --- | --- |
| Five environments, six typed diagnostics and CLI | Runnable offline |
| FastAPI, SQLite events and reports, deterministic provider, human approval | Verified offline and over loopback HTTP |
| OpenAI adapter | Native function-call protocol tested with a synthetic HTTP transport. Live behavior unverified |
| React dashboard, comparative evaluation, Compose and CI | Planned for Session 3 |

The [architecture](docs/ARCHITECTURE.md) describes how provider decisions and application controls fit together. The [evaluation design](docs/EVALUATION.md) defines how to measure evidence attribution, uncertainty and diagnostic cost. All observations are synthetic. The [security model](docs/SECURITY.md) covers data boundaries and simulated actions. See the [implementation checkpoints](docs/IMPLEMENTATION_PLAN.md) for the roadmap and current verification results.

For an opt-in live run, set `OPSPILOT_PROVIDER=openai` and `OPENAI_API_KEY` in the server environment before starting it. `OPSPILOT_MODEL` defaults to `gpt-5.4-mini`. Submitting an investigation in this mode sends its bounded synthetic context to OpenAI and can incur charges.
