# Implementation checkpoints

Use one chat per session. Open this file and AGENTS.md first. The critical path runs from stable evidence contracts through a verified investigation API to a reviewer-visible demo. Keep MCP, embeddings and additional agents on the optional roadmap.

## Session 1 — Contracts and simulation

Start from the approved brief. Create the project documents and ADRs, define five cases, and implement the checkout latency telemetry slice. Verify typed metrics and logs, deterministic ordering, error contracts and isolation from evaluation answers. Capture one query, its result and the suite command below.

## Session 2 — Investigation and human approval

Read AGENT_DESIGN, TOOL_SPECIFICATIONS, API_SPECIFICATION, DATA_MODEL and SECURITY. Extend the fixtures for the remaining cases and add deployments, runbooks, dependencies and history. Implement a bounded single-agent loop, mock and live adapters, citation validation, SQLite events, HTTP intake and atomic approval decisions. Test two different paths, inconclusive termination, failed tools, run limits, forged and repeated approvals. Save a reproducible API example for the frontend. Report live verification status separately.

## Session 3 — Dashboard and evaluation

Read the Session 2 API example, API_SPECIFICATION and EVALUATION. Build the React dashboard with polling, evidence-linked reports, calls and approval controls. Run the five cases and five failure conditions against the adaptive and fixed approaches. Add CI, Compose and measured README results. Verify a clean, key-free launch and full review/approval flow. Publish live results only for runs actually measured.

## Session 1 handoff

**Session 1 complete.** The repository contains the agreed specifications and seven ADRs. Five public scenario descriptions have separate evaluator expectations. Checkout latency has runnable telemetry.

**Verification.** From the repository root run `.\.venv\Scripts\python -m pytest -q`. All 21 tests passed with Python 3.13.1. Both README queries ran successfully. Evidence `chk-m002`, `chk-m003` and `chk-m004` show 40 active connections, capacity 40 and 18 waiters. Log `chk-l002` records a five-second acquisition timeout.

**Contracts.** See [tool schemas and errors](TOOL_SPECIFICATIONS.md) and [agent lifecycle](AGENT_DESIGN.md). The CLI accepts JSON on standard input and returns evidence IDs in a typed envelope.

## Latest handoff

**Session 2 complete.** All five environments have typed observations. The local API runs one bounded investigation agent with six diagnostics, persists its events and evidence, validates report citations and exposes operator decisions. The allowlisted action is a simulated rollback tied to a collected deployment ID and target service.

**Offline verification.** From the repository root, `.\.venv\Scripts\python -m pytest -q` passed 52 tests in 5.10 seconds with Python 3.13.1. `.\.venv\Scripts\python -m pip check` found no broken requirements. The mock provider produced cited probable causes for all five ordinary fixtures. Checkout used logs and pool metrics, search used logs and deployment history, and orders followed the dependency from orders to inventory metrics. Tests exercised missing evidence, tool failures, invalid citations, provider retry and run limits, restart recovery, forged decisions, concurrent replays, rejection and rollback after an audit-write failure.

**HTTP replay.** With a local operator token configured, run `.\.venv\Scripts\python -m uvicorn backend.api:create_app --factory --host 127.0.0.1 --port 8000`, then `.\.venv\Scripts\python docs/examples/session2.py` in a second terminal. The recorded key-free mock investigation used three provider turns and two diagnostics. The report cited `src-l001` and `src-rel001`. Operator approval recorded the simulated rollback of `search-4.8`. See the [captured exchange](examples/session2.json), [replay client](examples/session2.py) and [API specification](API_SPECIFICATION.md).

**Live verification.** The OpenAI adapter passed an offline transport contract test for native diagnostic selection, report correction and usage accounting. Paid requests made during this checkpoint totaled zero. Live model availability, selection quality, latency and cost remain unverified.

**Next entry point.** Session 3 starts with the captured exchange and the [evaluation design](EVALUATION.md). The React dashboard, fixed-workflow comparison, five failure-condition evaluations, CI and Compose remain open.

**Prompt for a fresh chat**

> Implement Session 3 from docs/IMPLEMENTATION_PLAN.md. Read AGENTS.md, docs/examples/session2.json, docs/API_SPECIFICATION.md and docs/EVALUATION.md. Build the reviewer dashboard against the existing local API and measure the offline adaptive and fixed workflows.
