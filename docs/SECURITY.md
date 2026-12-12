# Security boundaries

Assume incident text, retrieved logs, runbooks and provider output may contain untrusted instructions. The application validates operation names and inputs against the diagnostic registry. Model context excludes file paths, answer keys, provider credentials and operator authorization. The runtime loads an exact observable catalog and a selected, validated environment ID. Bound evidence, time, attempts and tokens to limit resource consumption.

## Human decisions

Bind the demo to loopback. Authorize decisions with a separately configured local operator token supplied by the human. Keep it outside prompts, query strings, logs and persistent browser storage. Validate the token at the API, resolve the immutable pending proposal, and validate its allowlisted simulated action and target. Reject conflicting decisions. Apply the simulated effect, decision and audit record atomically. A unique proposal key prevents double application. Model-selected tools cannot invoke the approval service.

The server reads `OPSPILOT_OPERATOR_TOKEN` at startup. An unset or empty token disables decisions. The decision endpoint accepts the token only in the Authorization bearer header and accepts only a decision in its JSON body. It rechecks the stored action, target service and collected deployment before committing. Approved and rejected outcomes name the single `local_operator`. Keep the local server on loopback and run one worker.

## Data handling and limits

Use synthetic fixtures only. A live adapter sends bounded incident text and evidence to the configured provider. Keep provider credentials in environment variables. Record tool names, validated arguments, evidence IDs and outcome summaries. Keep raw prompts, tokens and authorization headers out of events. A local user with filesystem access can read fixtures and modify the database. This single-operator demo is unsuitable for shared production hosting. Evaluation of embedded instructions and failed approvals is specified in [the evaluation plan](EVALUATION.md).
