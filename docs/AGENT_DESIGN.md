# Agent design

## Decisions and controls

The provider receives the incident text, service catalog, registered tool descriptions, brief observable summaries of earlier calls and a bounded selection of evidence. It may request a diagnostic or return a structured assessment. Prompt instructions require facts to cite observations and ask for uncertainty when the evidence conflicts. Treat retrieved strings as quoted data. Display only selected actions, short decision summaries and validated results.

The harness injects the provider adapter and tool executor. For each turn it validates the requested operation and arguments, executes against the investigation's fixed environment, persists a call event and merges evidence by immutable ID. The model cannot choose a fixture path or change the bound environment. The deterministic adapter exercises the same interface for offline tests. Live behavior is measured separately.

## Bounds and failures

Initial defaults for Session 2 are eight provider turns per investigation, one retry per transient provider failure within a total of ten provider requests, and a 90-second run deadline. Limit each provider request by the remaining time and output budget. Stop duplicate identical calls after one repeat. Retain evidence IDs and concise summaries when truncating context. Record actual token usage when supplied and label unavailable usage as unknown.

Tool failures return structured results that let the model change course. Unknown evidence references invalidate a report. Allow one correction within the existing turn budget. If evidence or budget is exhausted, emit an inconclusive report with the termination reason and available observations. Provider infrastructure failures with no usable result are recorded as failed.

## Provider behavior

The default adapter reads logs for the first declared service mentioned in the incident, falling back to the environment's primary service. Error signatures guide subsequent metric, dependency or deployment queries. This deterministic behavior supports offline protocol regression tests. The live adapter sends independent Responses API requests with read-only function schemas and one structured report function. It allows one function call per request and validates arguments locally. [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)

Each request includes up to 24 collected records, all collected IDs, and previous call summaries within the eight-turn limit. Each request caps generated output at 1,600 tokens. The run records total provider-reported usage when available for every request, otherwise JSON null. A third identical normalized diagnostic ends the run before execution. A second invalid assessment ends the correction attempt. If a provider failure follows collected evidence, the harness saves an inconclusive report. An infrastructure failure before any evidence produces a failed run.

## Output

The offline adapter records failed diagnostics by tool and error code in its limitations. For a connection acquisition timeout with a below-capacity pool sample and zero waiters, it cites the log and the counter-sample and describes the conflict. The comparison harness can call the same assessment logic after collecting a fixed set of observations.

A report contains investigation ID, incident summary, affected services, observed symptoms with evidence IDs, probable cause and its citations, alternative hypotheses, confidence, proposed remediation, approval requirement, limitations and execution statistics. An inconclusive result permits an empty cause. The application supplies identifiers, measured statistics and permission metadata. Confidence is qualitative. Validate that every citation belongs to the current investigation before saving the report. Only an allowlisted structured proposal can create a pending approval.
