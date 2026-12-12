# Structured and keyword retrieval

**Context.** A small set of service-specific observations and runbooks needs explainable retrieval.

**Alternatives.** Embeddings and a vector service would support semantic matching but require ingestion, tuning and another dependency.

**Decision.** Filter typed telemetry by service. Use literal log search and keyword runbook search.

**Rationale.** Each returned record maps directly to auditable source data.

**Consequences.** Synonyms can miss matches. Add semantic search only if evaluation shows meaningful retrieval failures.
