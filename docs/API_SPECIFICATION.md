# Investigation API

The FastAPI server exposes the following JSON resources under `/api`. The [runnable HTTP client](examples/session2.py) and its [captured JSON exchange](examples/session2.json) exercise the polling, citation and approval contracts for the frontend.

| Method and path | Contract |
| --- | --- |
| GET /scenarios | Public scenario ID, service names and incident description |
| POST /investigations | Accept scenario ID and optional custom incident text against that environment. Return 202 with ID and status |
| GET /investigations | Recent runs with ID, title, status and start time |
| GET /investigations/{id} | Status, summary, execution metrics, report and any pending or decided proposal |
| GET /investigations/{id}/events?after=N | Ordered events after the last seen integer ID. Return an empty list when caught up |
| POST /approvals/{id}/decision | Authorized local operator submits approve or reject for the stored target and action. Return recorded decision |

Use a short polling interval while a run is active. Fetch remaining events once the run reaches a terminal state. SSE would reduce idle reads but adds streaming and reconnect handling. WebSockets add bidirectional session state for a dashboard with one-way progress updates.

Invalid request bodies return 422, missing resources 404, missing operator authorization 403, and conflicting approval decisions 409. Repeating the same authorized decision returns the stored outcome. API responses must omit credentials, hidden answers and private model reasoning.

## Request and response fields

The source and Compose launches serve the built React client at `/` when `frontend/dist/index.html` is present. Open `/?run=<id>` to revisit an investigation. The client reads detail before each incremental event batch and stops polling after the terminal batch. A decision refreshes the report, proposal and activity. The operator token is held in component memory and supplied only to the decision request.

- Submit `{"scenario_id":"search-errors"}` to start a run. Optional `incident` replaces the catalog description and accepts 1–2,000 characters after trimming. The 202 response contains `id` and `status: "queued"`.
- The history endpoint returns the latest 100 runs. Detail includes the original `incident`, `scenario_id`, `provider`, lifecycle timestamps, `termination_reason`, final `metrics`, `report`, `evidence` and `approval`. A report and approval can each be null. A completed report has outcome `probable_cause` or `inconclusive`. Resolve each finding's `evidence_ids` against the detail response's evidence array.
- Events carry `id`, `timestamp`, `type` and `payload`. Start with `after=0`, then pass the last received ID. Pair `tool_call` and `tool_result` by `payload.call_id`. Successful results carry evidence IDs and failures carry an error code and message. A run can emit `provider_retry` and `report_invalid` events. Fetch detail and remaining events when status becomes completed, failed or interrupted.
- When `approval.status` is `pending`, send exactly `{"decision":"approve"}` or `{"decision":"reject"}` to its decision endpoint with an `Authorization: Bearer <local operator token>` header. A successful response includes the stored proposal, `status`, `decided_by`, `decided_at` and `effect`. A rollback effect names its target and release. Rejection leaves the effect null. Refreshing detail includes the decision, and the events endpoint returns `approval_decided`.
