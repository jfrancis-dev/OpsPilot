"""Bounded single-agent loop shared by the offline and live adapters."""

import asyncio
import json
from collections import Counter
from dataclasses import dataclass
from time import monotonic

from pydantic import ValidationError

from .assessment import Assessment, validate_assessment
from .diagnostics import TOOLS, execute, failure
from .providers import Provider, ProviderError, TransientError
from .store import Store


@dataclass(frozen=True)
class Limits:
    turns: int = 8
    requests: int = 10
    seconds: float = 90
    output_tokens: int = 1600


class Stop(Exception):
    pass


async def investigate(store: Store, run: str, env, incident: str, provider: Provider,
                      executor=execute, limits=Limits()):
    started = monotonic()
    deadline = started + limits.seconds
    evidence = {}
    calls = []
    repeats = Counter()
    requests = turns = tokens = 0
    usage_known = True
    correction = None
    assessment = None
    services = env.scenario.services
    status = "completed"
    store.start(run)
    try:
        while turns < limits.turns:
            context = {
                "incident": incident, "services": services, "calls": calls,
                "evidence": list(evidence.values())[-24:], "collected_ids": list(evidence),
                "report_feedback": correction,
            }
            for attempt in range(2):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise Stop("deadline")
                if requests >= limits.requests:
                    raise Stop("request_limit")
                if attempt == 0:
                    turns += 1
                requests += 1
                try:
                    decision = await asyncio.wait_for(
                        provider.decide(context, remaining, limits.output_tokens), timeout=remaining)
                    if decision.tokens is None:
                        usage_known = False
                    else:
                        tokens += decision.tokens
                    break
                except TimeoutError:
                    usage_known = False
                    raise Stop("deadline")
                except TransientError:
                    usage_known = False
                    if attempt == 1:
                        raise
                    store.event(run, "provider_retry", turn=turns)
            if monotonic() >= deadline:
                raise Stop("deadline")
            if decision.name == "finish_report":
                try:
                    draft = Assessment.model_validate(decision.arguments)
                    valid = validate_assessment(draft, services, evidence)
                except ValidationError:
                    valid = False
                if valid:
                    assessment = draft
                    break
                if correction:
                    raise Stop("invalid_report")
                correction = "Correct the report schema, affected services, citations and proposed release using collected observations."
                store.event(run, "report_invalid", turn=turns)
                continue

            tool = TOOLS.get(decision.name)
            name = decision.name if tool else "unregistered"
            arguments = {}
            if tool:
                try:
                    arguments = tool.schema.model_validate(decision.arguments).model_dump()
                except ValidationError:
                    pass  # The executor returns the structured argument error.
            key = (name, json.dumps(arguments, sort_keys=True))
            repeats[key] += 1
            if repeats[key] > 2:
                raise Stop("duplicate_call")
            call = len(calls) + 1
            store.event(run, "tool_call", call_id=call, tool=name, arguments=arguments)
            timed_out = False
            if tool is None:
                result = failure("unknown_tool", "Choose a registered read-only diagnostic.")
            elif not arguments:
                result = failure("invalid_arguments", "Arguments do not match the diagnostic schema.")
            elif arguments["service"] not in services:
                result = failure("unknown_service", "Service is absent from this environment.")
            else:
                try:
                    result = await asyncio.wait_for(
                        asyncio.to_thread(executor, env, name, arguments),
                        timeout=max(0, deadline - monotonic()),
                    )
                except TimeoutError:
                    timed_out = True
                    result = failure("tool_unavailable", "Run deadline reached during diagnostic.")
                except Exception:
                    result = failure("tool_unavailable", "The diagnostic could not be completed.")
            outcome = store.tool_result(run, call, name, result)
            calls.append({**outcome, "arguments": arguments})
            if result.ok:
                evidence.update((item.id, item.model_dump(mode="json")) for item in result.evidence)
            if timed_out or monotonic() >= deadline:
                raise Stop("deadline")
        if assessment is None:
            raise Stop("turn_limit")
        reason = "assessed" if assessment.probable_cause else "insufficient_evidence"
    except Stop as stop:
        reason = str(stop)
    except ProviderError:
        usage_known = False
        reason = "provider_error"
        status = "completed" if evidence else "failed"
    except Exception:
        usage_known = False
        reason, status = "internal_error", "failed"

    metrics = {"turns": turns, "provider_requests": requests, "tool_calls": len(calls),
               "evidence_count": len(evidence), "duration_ms": round((monotonic() - started) * 1000),
               "total_tokens": tokens if usage_known and requests else None}
    report = proposal = None
    if status == "completed":
        if assessment is None:
            symptoms = [{"text": f"Collected {r['kind']} observation from {r['service']}.",
                         "evidence_ids": [r["id"]]} for r in list(evidence.values())[:8]]
            assessment = Assessment(
                affected_services=[r for r in services if any(e["service"] == r for e in evidence.values())] or services[:1],
                observed_symptoms=symptoms, probable_cause=None, alternative_hypotheses=[], confidence="low",
                proposed_remediation=None, proposal=None, limitations=[f"Investigation ended with {reason}."],
            )
        report = assessment.model_dump()
        proposal = assessment.proposal
        report.update(investigation_id=run, incident_summary=incident, approval_required=bool(proposal),
                      outcome="probable_cause" if assessment.probable_cause else "inconclusive",
                      statistics=metrics)
    store.finish(run, status, reason, metrics, report, proposal)
