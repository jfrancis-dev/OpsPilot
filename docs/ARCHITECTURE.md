# Architecture

One FastAPI worker serves the built React dashboard and JSON API from the same origin. The Compose image builds the browser assets with Node and runs the API as an unprivileged user with a named SQLite volume. The evaluator drives the API in process with an isolated store and injectable provider and diagnostic executor.

```mermaid
flowchart LR
    Human[Local operator] --> UI[React dashboard]
    UI --> API[FastAPI in one local process]
    API --> Harness[Investigation harness]
    Harness <--> Adapter[Mock or live provider adapter]
    Harness --> Executor[Read-only tool executor]
    Executor --> Fixtures[Observable fixture catalog]
    API --> Approval[Human approval service]
    Approval --> DB[(SQLite)]
    Harness --> DB
    Evaluator[Offline evaluator] --> Answers[Private answer keys]
    Evaluator --> API
```

The agent chooses diagnostics and interprets results. The harness owns permissions, validation, budgets and persistence. A single store holds investigation state and ordered events, which lets the UI reconstruct progress after refresh. Polling introduces a short display delay and avoids a separate event broker. The evaluator scores final public outputs in a separate process or test context.

```mermaid
sequenceDiagram
    participant U as Operator
    participant A as API
    participant H as Harness
    participant P as Provider
    participant T as Executor
    U->>A: Submit incident
    A-->>U: Investigation ID
    A->>H: Start bounded job
    loop Until report or execution limit
        H->>P: Incident, evidence and permitted schemas
        P-->>H: Diagnostic request or report
        opt Diagnostic selected
            H->>T: Validate and execute
            T-->>H: Evidence or typed error
        end
        H->>H: Persist observable progress
    end
    U->>A: Poll events and fetch report
```

```mermaid
sequenceDiagram
    participant H as Harness
    participant S as Store
    participant U as Human operator
    participant A as Approval service
    H->>S: Save report and pending proposal
    U->>A: Approve or reject identified proposal
    A->>A: Verify operator and allowlisted target
    A->>S: Atomically decide, audit and apply approved simulated effect
    S-->>U: Persisted outcome through API
```

Use a single backend worker for the local demo. On startup mark abandoned running investigations interrupted and preserve evidence. Handle transient provider errors inside a bounded retry policy. See [agent lifecycle](AGENT_DESIGN.md), [data model](DATA_MODEL.md), [trust boundaries](SECURITY.md) and the [decision records](adr/01-harness.md).
