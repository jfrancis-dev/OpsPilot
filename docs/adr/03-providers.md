# Provider adapters

**Context.** Reviewers need offline execution and a real native tool-calling path.

**Alternatives.** Direct SDK calls inside the loop are simpler but couple tests to credentials and provider message formats.

**Decision.** Inject a deterministic adapter or an OpenAI adapter selected by configuration. Use a configurable live model, initially gpt-5.4-mini.

**Rationale.** One narrow decision interface preserves tool and report validation across modes. Native function calling is documented in [the provider guide](https://developers.openai.com/api/docs/guides/function-calling).

**Consequences.** Mock tests measure protocol behavior. Live model availability, quality and actual cost need their own checks.
