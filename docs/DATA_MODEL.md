# Data model

## Observable fixtures

`fixtures/scenarios.json` lists public IDs, service names and intake text. Each populated environment has one JSON telemetry file. Records have stable globally scoped evidence IDs, UTC timestamps and typed payloads. A scenario limits its records to declared services. A case's hidden expectations live in `evals/` and are read only by evaluators. New observations must receive new IDs.

## Planned SQLite records

| Record | Ownership and relationships |
| --- | --- |
| Investigation | One environment, user-supplied text, lifecycle status, provider mode, start/end times, terminal reason |
| Event | Append-only sequence per investigation, event type and bounded JSON payload. Tool call and result share a call ID |
| Evidence | Collected observation keyed by investigation and fixture ID. Retains source tool, structured content and timestamp |
| Report | One validated assessment per investigation with citations resolving to its collected evidence |
| Approval | Immutable proposed action and target, pending/approved/rejected state and identity of deciding local operator |
| Simulated effect and audit | A unique effect per approved proposal and an audit entry for each decision. Persist outcome and effect in one transaction |

Investigation states are queued, running, completed, failed or interrupted. An inconclusive assessment can complete normally. Approval state is independent so a report remains readable while the operator considers the recommendation. SQLite retains progress across browser refreshes. Disposable offline tests use isolated stores.
