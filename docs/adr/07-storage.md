# SQLite persistence

**Context.** A local demo needs durable progress events, reports and race-safe approvals.

**Alternatives.** An in-memory store loses history on restart. A database server requires extra setup.

**Decision.** Use SQLite transactions and unique keys for investigation evidence and approved effects.

**Rationale.** One database file supports the query and atomicity needs of a local modular monolith. See [SQLite transactions](https://www.sqlite.org/lang_transaction.html).

**Consequences.** Write concurrency is limited. Keep transactions short and run a single backend process for the MVP.
