# Custom execution harness

**Context.** The portfolio must show how a model selects the next diagnostic and how the application enforces limits.

**Alternatives.** A fixed workflow is easy to replay. A general orchestration framework supplies retries and tracing.

**Decision.** Build a small iterative harness with an injected provider and explicit executor.

**Rationale.** The harness makes evidence handling and termination visible. A fixed all-tools workflow serves as the evaluation baseline.

**Consequences.** We own retries, event persistence and validation and must test each failure path.
