# Investigation API

Session 1 exposes diagnostics through the CLI in the README. Session 2 will expose the following JSON resources under `/api`.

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
