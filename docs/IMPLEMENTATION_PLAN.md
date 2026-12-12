# Implementation checkpoints

Use one chat per session. Open this file and AGENTS.md first. The critical path runs from stable evidence contracts through a verified investigation API to a reviewer-visible demo. Keep MCP, embeddings and additional agents on the optional roadmap.

## Session 1 — Contracts and simulation

Start from the approved brief. Create the project documents and ADRs, define five cases, and implement the checkout latency telemetry slice. Verify typed metrics and logs, deterministic ordering, error contracts and isolation from evaluation answers. Capture one query, its result and the suite command below.

## Session 2 — Investigation and human approval

Read AGENT_DESIGN, TOOL_SPECIFICATIONS, API_SPECIFICATION, DATA_MODEL and SECURITY. Extend the fixtures for the remaining cases and add deployments, runbooks, dependencies and history. Implement a bounded single-agent loop, mock and live adapters, citation validation, SQLite events, HTTP intake and atomic approval decisions. Test two different paths, inconclusive termination, failed tools, run limits, forged and repeated approvals. Save a reproducible API example for the frontend. Report live verification status separately.

## Session 3 — Dashboard and evaluation

Read the Session 2 API example, API_SPECIFICATION and EVALUATION. Build the React dashboard with polling, evidence-linked reports, calls and approval controls. Run the five cases and five failure conditions against the adaptive and fixed approaches. Add CI, Compose and measured README results. Verify a clean, key-free launch and full review/approval flow. Publish live results only for runs actually measured.

## Latest handoff

**Session 1 complete.** The repository contains the agreed specifications and seven ADRs. Five public scenario descriptions have separate evaluator expectations. Checkout latency has runnable telemetry.

**Verification.** From the repository root run `.\.venv\Scripts\python -m pytest -q`. All 21 tests passed with Python 3.13.1. Both README queries ran successfully. Evidence `chk-m002`, `chk-m003` and `chk-m004` show 40 active connections, capacity 40 and 18 waiters. Log `chk-l002` records a five-second acquisition timeout.

**Contracts.** See [tool schemas and errors](TOOL_SPECIFICATIONS.md) and [agent lifecycle](AGENT_DESIGN.md). The CLI accepts JSON on standard input and returns evidence IDs in a typed envelope.

**Open work.** The remaining four environments need telemetry. The provider loop, API and approvals are the next implementation checkpoint. Live-provider behavior is unverified.

**Prompt for a fresh chat**

> Implement Session 2 from docs/IMPLEMENTATION_PLAN.md. Read AGENTS.md, the Session 1 checkpoint and the linked agent, tool, data, security and API contracts. Deliver the investigation and human approval API, run the checkpoint tests, and save a reproducible API example for Session 3.
