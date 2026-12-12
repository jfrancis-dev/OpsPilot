# OpsPilot

OpsPilot investigates five synthetic incidents through a local API. A single agent chooses diagnostics, cites the observations behind its assessment and can propose a simulated release rollback. SQLite keeps the report, evidence, event history and operator decision across restarts.

## Review an investigation

From the repository root, start Docker Compose. The initial build downloads dependencies. The running demo uses local fixtures, bundled React assets and the mock provider.

```sh
docker compose up --build --wait
```

Open the [local dashboard](http://127.0.0.1:8000). Select **Search errors** and choose **Start investigation**. In the report, select `src-rel001` to inspect the release, then `src-l001` to read the decoder error. **Activity** shows the arguments and results for each diagnostic. Use **Run history** to revisit the report after a refresh.

To exercise an approval, set `OPSPILOT_OPERATOR_TOKEN` in the shell that launches Compose and run `docker compose up --wait` again. For example, PowerShell can prompt for a local demo token using the command below. Enter the same value under **Operator decision**, then approve or reject the simulated rollback of `search-4.8`. The default empty token permits read-only review and investigation intake. No model API key is required.

```powershell
$env:OPSPILOT_OPERATOR_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Choose local operator token' -AsSecureString)).Password
docker compose up --wait
```

Run `docker compose down` to stop the demo. The named volume keeps investigation history. Set `OPSPILOT_PORT` before launch to choose another loopback port.

## Measured offline results

One mock run per workflow on each of five ordinary incidents and five failure conditions produced the following results.

| Measurement | Adaptive | Fixed |
| --- | ---: | ---: |
| Completed investigations | 10/10 | 10/10 |
| Accepted causes on ordinary incidents | 5/5 | 4/5 |
| Failure conditions passed | 5/5 | 5/5 |
| Diagnostic calls across all runs | 20 | 60 |
| Supported citation references | 38/38 | 35/35 |
| Median investigation duration on the verification machine | 82.5 ms | 220.5 ms |

The adaptive investigation followed the orders dependency and queried inventory's reservation error rate. The fixed workflow issued each diagnostic once on orders and returned an inconclusive report. Both workflows cited the conflicting checkout observations, documented the unavailable diagnostic and left unauthorized decisions pending. All 20 runs used the deterministic mock. Provider spend was $0 and token usage was unavailable. See the [scoring rules](docs/EVALUATION.md) and [per-run measurements](evals/offline-results.json).

## Run from source

From the repository root on Windows, use Python 3.11+ and Node.js 22.12+ to build the dashboard and launch one API worker. The API also runs independently when the frontend build is absent.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements-dev.txt
npm ci --prefix frontend
npm run build --prefix frontend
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
.\.venv\Scripts\python -m evals.run
```

## Example investigation

The checkout alert reports intermittent 503 responses. At 14:05 UTC the pool has 40 active connections against a configured maximum of 40, and 18 requests are waiting. The application logs a connection acquisition timeout just after that sample. Together those observations support pool exhaustion as the immediate cause. They leave open why connections stayed busy. Inspect the stable IDs in the JSON output to trace each observation back to the fixture.

## Delivery status

| Component | Status |
| --- | --- |
| Five environments, six typed diagnostics and CLI | Runnable offline |
| FastAPI, SQLite events and reports, deterministic provider, human approval | Verified offline and over loopback HTTP |
| OpenAI adapter | Native function-call protocol tested with a synthetic HTTP transport. Live behavior unverified |
| React dashboard and Compose | Verified in a browser against the local container, including both decisions |
| Comparative evaluator and CI | Offline suite exercises the 20-run matrix. GitHub Actions also builds Compose and exercises browser review |

The [architecture](docs/ARCHITECTURE.md) describes how provider decisions and application controls fit together. The [evaluation design](docs/EVALUATION.md) defines how to measure evidence attribution, uncertainty and diagnostic cost. All observations are synthetic. The [security model](docs/SECURITY.md) covers data boundaries and simulated actions. See the [implementation checkpoints](docs/IMPLEMENTATION_PLAN.md) for the roadmap and current verification results.

For an opt-in live run, set `OPSPILOT_PROVIDER=openai` and `OPENAI_API_KEY` in the server environment before starting it. `OPSPILOT_MODEL` defaults to `gpt-5.4-mini`. Submitting an investigation in this mode sends its bounded synthetic context to OpenAI and can incur charges.
