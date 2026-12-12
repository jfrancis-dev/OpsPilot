# Synthetic operational data

**Context.** The demo needs realistic failures with known, reproducible evidence.

**Alternatives.** A live integration would require infrastructure, access controls and operational data.

**Decision.** Ship curated observable fixtures and keep evaluator-only expectations in a separate tree.

**Rationale.** Static fixtures yield stable evidence references and let a reviewer reproduce a failure offline.

**Consequences.** Coverage and realism depend on the authored cases. Custom intake analyses only the selected environment.
