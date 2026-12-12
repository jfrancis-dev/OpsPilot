# Working on OpsPilot

Build a local portfolio demo of one evidence-grounded investigation agent working on synthetic incidents. Start with the current checkpoint in [the implementation plan](docs/IMPLEMENTATION_PLAN.md). Read the linked specification for the subsystem being changed.

- Keep application code in `backend/` and `frontend/`, observable data in `fixtures/`, scoring and private answer keys in `evals/`, and integration or contract tests in `tests/`.
- Validate external inputs at their boundary. Keep provider selection injectable and application policy independent of model output. Give tools explicit schemas, bounded outputs, stable evidence IDs, and structured errors.
- Runtime modules may load only observable fixtures. Never pass evaluator records, credentials or approval capabilities to the model. Use synthetic data in examples and tests.
- Exercise each changed contract through its public entry point. Run the offline suite from the repository root with `python -m pytest -q` in the configured environment. Keep paid evaluations opt-in.
- Update the owning specification when behavior changes. Keep the README honest about runnable features. Close each session with its commands, measured results, unresolved work and next entry point in the implementation plan.
- Prefer the smallest change that meets the active checkpoint. New infrastructure, agents and integrations need a demonstrated requirement. Keep speculative work in the roadmap.
