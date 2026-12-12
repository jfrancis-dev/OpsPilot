# Application-enforced human approval

**Context.** An untrusted provider can recommend a change. Only a human operator may authorize its simulated effect.

**Alternatives.** Prompt-only approval cannot enforce identity or single execution. A distributed workflow service adds operational overhead.

**Decision.** Use an authorized local decision endpoint and a transaction that binds the stored proposal, decision, audit and effect.

**Rationale.** The registry contains only diagnostic operations and the approval service enforces its own authority.

**Consequences.** The local token is a single-operator credential. Deployment for multiple operators needs a stronger identity model.
