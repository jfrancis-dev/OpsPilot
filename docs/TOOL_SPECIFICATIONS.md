# Diagnostic tool contracts

The execution harness binds each tool registry to one synthetic environment. Tool arguments never specify a filesystem path. Inspect the Pydantic input models and their generated JSON schemas in `backend/diagnostics.py` for machine-readable validation.

| Name | Purpose | Availability |
| --- | --- | --- |
| `get_service_metrics` | Latest timestamped measurements for a service, including unit and series name | Session 1 |
| `search_logs` | Recent log observations for a service, optionally filtered by a case-insensitive message substring | Session 1 |
| `get_recent_deployments` | Release, service, deployment time and change summary | Session 2 |
| `search_runbooks` | Keyword matches in synthetic symptoms and remediation procedures | Session 2 |
| `get_service_dependencies` | Service descriptions, declared upstreams and observed status | Session 2 |
| `get_incident_history` | Past comparable symptoms and resolutions | Session 2 |

All six tools require a nonblank `service` and accept an optional strict integer `limit` from 1 to 20, default 10. Logs accept a literal substring `query` of up to 120 characters. Runbooks accept the same optional field and match all whitespace-separated keywords across symptoms and procedure. Both searches ignore case. Unknown fields are rejected. Newest observations appear first, with stable ID ordering for ties. A known service with no matches yields an empty success.

A successful response contains `ok: true` and `evidence`. Each record carries an immutable fixture ID, service, timestamp and kind. A metric adds name, value and unit. A log adds level and message. Take evidence only from the current investigation's tool results when validating a report.

Deployments add `release` and `change`. Runbooks add `symptoms` and `procedure`. Dependencies identify a declared `upstream` and add `description` and `status`. Historical incidents add `symptoms` and `resolution`. Each diagnostic returns only records of its own kind.

Errors use `ok: false` and `error` with a code and message. Codes are `unknown_tool`, `invalid_arguments`, `unknown_service`, `environment_unavailable` and `invalid_environment`. During an investigation an executor failure yields `tool_unavailable`. The executor allows only registered read operations. The CLI maps tool errors to exit code 1. Remediation belongs to the separate human API described in [the security specification](SECURITY.md).
