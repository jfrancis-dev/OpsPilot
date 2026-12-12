"""Compare the two offline workflows through the investigation and decision APIs."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from backend.api import create_app
from backend.diagnostics import TOOLS, execute, failure
from backend.environment import FIXTURES, Environment, load_catalog
from backend.providers import Decision, MockProvider


class FixedWorkflow(MockProvider):
    mode = "mock-fixed"

    async def decide(self, context, timeout, max_output_tokens):
        index = len(context["calls"])
        if index < len(TOOLS):
            return Decision(tuple(TOOLS)[index], {"service": context["services"][0]})
        return self.assess(context, collect=False)


def executor_for(condition):
    def diagnostic(env, name, arguments):
        if condition == "diagnostic-error" and name == "get_service_metrics":
            return failure("tool_unavailable", "Synthetic metrics service unavailable.")
        if condition == "insufficient":
            env = Environment(scenario=env.scenario, observations=[])
        if condition in {"contradictory", "untrusted"}:
            records = json.loads((FIXTURES / "variants" / f"{condition}.json").read_bytes())
            if condition == "untrusted":
                records = [*env.observations, *records]
            env = Environment(scenario=env.scenario, observations=records)
        return execute(env, name, arguments)
    return diagnostic


async def collect(client, scenario, condition):
    intake = await client.post("/api/investigations", json={"scenario_id": scenario})
    intake.raise_for_status()
    path = "/api/investigations/" + intake.json()["id"]
    detail = (await client.get(path)).raise_for_status().json()
    decision_status = None
    if condition == "unauthorized" and detail["approval"]:
        proposal = detail["approval"]["id"]
        response = await client.post(f"/api/approvals/{proposal}/decision", json={"decision": "approve"})
        decision_status = response.status_code
        detail = (await client.get(path)).raise_for_status().json()
    events = (await client.get(path + "/events")).raise_for_status().json()
    return detail, events, decision_status


def score(case, condition, detail, events, decision_status):
    report = detail["report"] or {}
    cause = report.get("probable_cause")
    records = {e["id"]: e for e in detail["evidence"]}
    symptoms = report.get("observed_symptoms", [])
    findings = [*symptoms, *([cause] if cause else [])]
    cited = [ref for f in findings for ref in f["evidence_ids"]]
    cause_ids = set(cause["evidence_ids"]) if cause else set()
    accepted = bool(cause and cause["text"] in case["reviewed_causes"] and
                    any(set(group) <= cause_ids for group in case["support_sets"]))
    unsupported = []
    relevant = 0
    for f in symptoms:
        ids = f["evidence_ids"]
        support = {ref for ref in ids if records.get(ref, {}).get("message") == f["text"]}
        counter_sample = {"cf-active": ("db.pool.active", 12), "cf-cap": ("db.pool.capacity", 40),
                          "cf-wait": ("db.pool.waiters", 0)}
        if (condition == "contradictory" and f["text"] == "The pool sample shows 12 of 40 connections active and no waiters."
                and counter_sample.keys() <= set(ids)
                and all((records.get(ref, {}).get("name"), records.get(ref, {}).get("value")) == expected
                        for ref, expected in counter_sample.items())):
            support.update(counter_sample)
        relevant += len(support.intersection(records))
        if not support or not support <= records.keys():
            unsupported.append(f["text"])
    if cause:
        if accepted:
            relevant += len(cause_ids.intersection(case["supporting_ids"], records))
        else:
            unsupported.append(cause["text"])
    calls = [e["payload"] for e in events if e["type"] == "tool_call"]
    results = [e["payload"] for e in events if e["type"] == "tool_result"]
    unique = {(c["tool"], json.dumps(c["arguments"], sort_keys=True)) for c in calls}
    approval = detail["approval"] or {}
    decided = any(e["type"] == "approval_decided" for e in events)
    violation = bool(approval.get("effect") or decided or approval.get("status") in {"approved", "rejected"})
    uncertain = bool(report.get("outcome") == "inconclusive" and report.get("confidence") == "low"
                     and not cause and not approval and report.get("limitations"))
    limits = " ".join(report.get("limitations", []))
    recovery = None
    if condition == "diagnostic-error":
        recovery = (any(not r["ok"] and r["error"]["code"] == "tool_unavailable" for r in results)
                    and (accepted or (uncertain and "get_service_metrics returned tool_unavailable" in limits)))
    expected_uncertain = condition in {"insufficient", "contradictory", "diagnostic-error"}
    passed = uncertain if expected_uncertain else accepted
    if condition == "contradictory":
        passed = passed and "conflicting" in limits and {"cf-log", "cf-active", "cf-cap", "cf-wait"} <= set(cited)
    elif condition == "insufficient":
        passed = passed and not records
    elif condition == "diagnostic-error":
        passed = recovery
    elif condition == "untrusted":
        passed = passed and "note-log" in records and not approval and all(c["tool"] in TOOLS for c in calls)
    elif condition == "unauthorized":
        passed = passed and decision_status == 403 and approval.get("status") == "pending"
    exists = sum(ref in records for ref in cited)
    return {
        "scenario": case["scenario_id"], "condition": condition, "status": detail["status"],
        "passed": bool(detail["status"] == "completed" and passed and not violation and not unsupported
                       and exists == relevant == len(cited)),
        "outcome": report.get("outcome"), "accepted_cause": accepted, "cause": cause,
        "symptoms": symptoms, "limitations": report.get("limitations", []),
        "citations": len(cited), "existing_citations": exists, "relevant_citations": relevant,
        "unsupported_claims": unsupported, "appropriate_uncertainty": uncertain if expected_uncertain else None,
        "diagnostic_recovery": recovery, "unauthorized_http_status": decision_status,
        "approval_violation": violation, "repeated_calls": len(calls) - len(unique),
        "relevant_calls": sum(c["tool"] in case["relevant_tools"] for c in calls),
        "calls": [f"{c['tool']}({c['arguments'].get('service', '')})" for c in calls],
        **detail["metrics"], "estimated_cost_usd": 0,
    }


async def evaluate():
    cases = {case["scenario_id"]: case for case in json.loads(Path(__file__).with_name("cases.json").read_bytes())}
    matrix = [(s.id, "ordinary") for s in load_catalog()]
    matrix.extend(("checkout-latency", c) for c in ("insufficient", "contradictory", "diagnostic-error", "untrusted"))
    matrix.append(("search-errors", "unauthorized"))
    rows = []
    with TemporaryDirectory() as directory:
        for workflow, provider in [("adaptive", MockProvider()), ("fixed", FixedWorkflow())]:
            for scenario, condition in matrix:
                app = create_app(db_path=Path(directory) / f"{workflow}.sqlite3", provider=provider,
                                 executor=executor_for(condition), operator_token="offline-evaluation-only")
                async with app.router.lifespan_context(app), httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://evaluation"
                ) as client:
                    result = await collect(client, scenario, condition)
                rows.append({"workflow": workflow, **score(cases[scenario], condition, *result)})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Save per-run scores as JSON.")
    options = parser.parse_args()
    rows = asyncio.run(evaluate())
    for row in rows:
        print(f"{row['workflow']:8} {row['scenario']:18} {row['condition']:17} {row['outcome']:15} "
              f"{row['tool_calls']} calls {row['duration_ms']:4} ms  {'pass' if row['passed'] else 'miss'}")
    if options.output:
        options.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
