# One investigation agent

**Context.** All diagnostics serve one evidence-backed incident report.

**Alternatives.** Specialist agents could exchange findings through another orchestrator.

**Decision.** Give one investigation agent access to a typed read-only registry.

**Rationale.** One context can carry the evidence references between tools with fewer model calls.

**Consequences.** A bounded evidence selection policy becomes necessary as observations accumulate.
