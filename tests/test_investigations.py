import asyncio
from contextlib import asynccontextmanager
import json
import sqlite3

import httpx
import pytest

from backend.api import create_app
from backend.diagnostics import execute
from backend.investigation import Limits
from backend.providers import Decision, MockProvider, OpenAIProvider, ProviderError, TransientError

pytestmark = pytest.mark.anyio
TOKEN = "synthetic-operator-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def api(tmp_path, **options):
    options.setdefault("operator_token", TOKEN)
    options.setdefault("provider", MockProvider())
    app = create_app(db_path=tmp_path / "runs.db", **options)
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


async def investigate(client, scenario="search-errors", **intake):
    accepted = await client.post("/api/investigations", json={"scenario_id": scenario, **intake})
    assert accepted.status_code == 202 and accepted.json()["status"] == "queued"
    path = "/api/investigations/" + accepted.json()["id"]
    detail = (await client.get(path)).json()
    events = (await client.get(path + "/events")).json()
    assert events[0]["type"] == "queued" and events[-1]["type"] == detail["status"]
    assert (await client.get(path + "/events", params={"after": events[-1]["id"]})).json() == []
    assert (await client.get(path + "/events", params={"after": events[0]["id"]})).json() == events[1:]
    return detail, events


async def test_all_scenarios_take_evidence_specific_paths(tmp_path):
    async with api(tmp_path) as client:
        catalog = (await client.get("/api/scenarios")).json()
        assert len(catalog) == 5
        paths = {}
        global_ids = set()
        for case in catalog:
            run, events = await investigate(client, case["id"], incident="Investigate the selected service.")
            ids = {e["id"] for e in run["evidence"]}
            assert not ids & global_ids
            global_ids.update(ids)
            report = run["report"]
            assert report["investigation_id"] == run["id"] and report["incident_summary"] == run["incident"]
            assert run["termination_reason"] == "assessed" and report["outcome"] == "probable_cause"
            assert report["statistics"] == run["metrics"]
            assert run["metrics"]["total_tokens"] is None
            for finding in [*report["observed_symptoms"], report["probable_cause"]]:
                assert set(finding["evidence_ids"]) <= ids
            calls = [e["payload"] for e in events if e["type"] == "tool_call"]
            results = [e["payload"] for e in events if e["type"] == "tool_result"]
            assert [c["call_id"] for c in calls] == [r["call_id"] for r in results]
            assert ids == {ref for result in results for ref in result["evidence_ids"]}
            paths[case["id"]] = [(c["tool"], c["arguments"]["service"]) for c in calls]
        assert paths["checkout-latency"][-1] == ("get_service_metrics", "checkout")
        assert paths["search-errors"][-1] == ("get_recent_deployments", "search")
        assert paths["order-delays"][-2:] == [("get_service_dependencies", "orders"), ("get_service_metrics", "inventory")]
        assert len((await client.get("/api/investigations")).json()) == 5


async def test_intake_and_missing_resources(tmp_path):
    async with api(tmp_path) as client:
        for extra in [{"scenario_id": "../evals"}, {"incident": " "}, {"incident": "x" * 2001},
                      {"provider": "openai"}, {"action": "approve"}]:
            res = await client.post("/api/investigations", json={"scenario_id": "search-errors", **extra})
            assert res.status_code == 422
        res = await client.post("/api/investigations", json={"scenario_id": "absent"})
        assert res.status_code == 404
        for path in ["/api/investigations/absent", "/api/investigations/absent/events"]:
            assert (await client.get(path)).status_code == 404
        assert (await client.get("/api/investigations/absent/events?after=-1")).status_code == 422
        assert (await client.get("/api/investigations")).json() == []


class Script:
    mode = "test"

    def __init__(self, *steps):
        self.steps = iter(steps)
        self.contexts = []

    async def decide(self, context, timeout, max_output_tokens):
        assert TOKEN not in json.dumps(context) and 0 < timeout <= 90 and max_output_tokens > 0
        self.contexts.append(context)
        step = next(self.steps)
        if isinstance(step, Exception):
            raise step
        return step


LOGS = Decision("search_logs", {"service": "search"}, tokens=7)
DEPLOY = Decision("get_recent_deployments", {"service": "search"}, tokens=2)


def assessment(ref="src-l001", **changes):
    return Decision("finish_report", {
        "affected_services": ["search"], "observed_symptoms": [],
        "probable_cause": {"text": "Facet decoding failed.", "evidence_ids": [ref]},
        "alternative_hypotheses": [], "confidence": "medium",
        "proposed_remediation": None, "proposal": None, "limitations": [], **changes,
    }, tokens=4)


async def test_corrects_foreign_citations(tmp_path):
    provider = Script(LOGS, assessment("chk-l002"), assessment())
    async with api(tmp_path, provider=provider) as client:
        run, events = await investigate(client)
    assert run["report"]["probable_cause"]["evidence_ids"] == ["src-l001"]
    assert run["metrics"]["total_tokens"] == 15
    assert "report_invalid" in [e["type"] for e in events]
    assert provider.contexts[-1]["report_feedback"]


@pytest.mark.parametrize("invalid", [
    assessment("src-rel001"), assessment(affected_services=["gateway"]),
    assessment(proposed_remediation="Revert.", proposal={"action": "rollback_release", "target": "search",
                                                        "deployment_id": "src-l001"}),
    assessment(proposal={"action": "delete_service", "target": "search", "deployment_id": "src-l001"}),
    assessment(observed_symptoms=[{"text": "Unknown.", "evidence_ids": ["invented"]}]),
    assessment(approval_required=False),
])
async def test_repeated_invalid_reports_finish_without_proposals(tmp_path, invalid):
    async with api(tmp_path, provider=Script(LOGS, invalid, invalid)) as client:
        run, _ = await investigate(client)
    assert run["termination_reason"] == "invalid_report"
    assert run["report"]["outcome"] == "inconclusive" and run["report"]["probable_cause"] is None
    assert run["approval"] is None and run["report"]["observed_symptoms"]


@pytest.mark.parametrize(("steps", "limits", "reason", "requests"), [
    ([LOGS, LOGS, LOGS], Limits(), "duplicate_call", 3),
    ([LOGS], Limits(turns=1), "turn_limit", 1),
    ([TransientError(), LOGS], Limits(requests=2), "request_limit", 2),
    ([ProviderError()], Limits(), "provider_error", 1),
    ([TransientError(), TransientError()], Limits(), "provider_error", 2),
    ([LOGS, ProviderError()], Limits(), "provider_error", 2),
])
async def test_bounded_termination(tmp_path, steps, limits, reason, requests):
    async with api(tmp_path, provider=Script(*steps), limits=limits) as client:
        run, events = await investigate(client)
    assert run["termination_reason"] == reason and run["metrics"]["provider_requests"] == requests
    if reason == "provider_error" and not run["evidence"]:
        assert run["status"] == "failed" and run["report"] is None
    else:
        assert run["status"] == "completed" and run["report"]["outcome"] == "inconclusive"
    if reason == "duplicate_call":
        assert run["metrics"]["tool_calls"] == 2
    if isinstance(steps[0], TransientError):
        assert sum(e["type"] == "provider_retry" for e in events) == 1


async def test_deadline_cancels_slow_provider(tmp_path):
    class Slow(MockProvider):
        async def decide(self, *args):
            await asyncio.sleep(30)

    async with api(tmp_path, provider=Slow(), limits=Limits(seconds=0.1)) as client:
        run, _ = await asyncio.wait_for(investigate(client), 5)
    assert run["termination_reason"] == "deadline" and run["approval"] is None


async def test_tools_can_fail_and_agent_can_change_course(tmp_path):
    def faulty(env, name, args):
        if name == "get_recent_deployments":
            raise OSError("private exception detail")
        return execute(env, name, args)
    provider = Script(DEPLOY, Decision("approve", {"token": "private-field"}),
                      Decision("search_logs", {"path": "private-field"}), LOGS, assessment())
    async with api(tmp_path, provider=provider, executor=faulty) as client:
        run, events = await investigate(client)
    assert run["termination_reason"] == "assessed"
    assert [c["error"]["code"] for c in provider.contexts[-1]["calls"] if not c["ok"]] == [
        "tool_unavailable", "unknown_tool", "invalid_arguments"]
    assert "private-field" not in json.dumps(events) and "private exception" not in json.dumps(events)


async def test_empty_diagnostics_finish_inconclusively(tmp_path):
    from backend.diagnostics import Success
    async with api(tmp_path, executor=lambda *args: Success(evidence=[])) as client:
        run, _ = await investigate(client)
    assert run["termination_reason"] == "insufficient_evidence"
    assert run["report"]["confidence"] == "low" and run["evidence"] == [] and run["approval"] is None


async def test_custom_intake_selects_a_declared_service(tmp_path):
    async with api(tmp_path) as client:
        run, events = await investigate(client, "checkout-latency", incident="Investigate catalog timeouts.")
    assert events[2]["payload"]["arguments"]["service"] == "catalog"
    assert run["report"]["outcome"] == "inconclusive" and run["approval"] is None


async def test_deadline_drops_late_diagnostic_result(tmp_path):
    import time
    def slow(env, name, arguments):
        time.sleep(0.5)
        return execute(env, name, arguments)
    async with api(tmp_path, provider=Script(LOGS), executor=slow, limits=Limits(seconds=0.2)) as client:
        run, events = await investigate(client)
    assert run["termination_reason"] == "deadline" and run["evidence"] == []
    assert [e["payload"]["ok"] for e in events if e["type"] == "tool_result"] == [False]


@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_authorized_decision_is_atomic_and_replayable(tmp_path, decision):
    async with api(tmp_path) as client:
        run, _ = await investigate(client)
        proposal = run["approval"]
        url = "/api/approvals/" + proposal["id"] + "/decision"
        body = {"decision": decision}
        for headers in [{}, {"Authorization": "Bearer wrong"}]:
            assert (await client.post(url, json=body, headers=headers)).status_code == 403
        for forged in [{"target": "catalog"}, {"action": "approve"}, {"decided_by": "local_operator"}]:
            assert (await client.post(url, json={**body, **forged}, headers=AUTH)).status_code == 422
        assert (await client.post("/api/approvals/absent/decision", json=body, headers=AUTH)).status_code == 404
        before = (await client.get("/api/investigations/" + run["id"])).json()
        assert before["approval"]["status"] == "pending" and before["approval"]["effect"] is None
        replies = await asyncio.gather(*(client.post(url, json=body, headers=AUTH) for _ in range(5)))
        assert all(r.status_code == 200 and r.json() == replies[0].json() for r in replies)
        result = replies[0].json()
        assert result["status"] == {"approve": "approved", "reject": "rejected"}[decision]
        assert result["effect"] == ({"action": "rollback_release", "target": "search", "release": "search-4.8"}
                                    if decision == "approve" else None)
        opposite = {"decision": "reject" if decision == "approve" else "approve"}
        assert (await client.post(url, json=opposite, headers=AUTH)).status_code == 409
    async with api(tmp_path, operator_token="") as reopened:
        persisted = (await reopened.get("/api/investigations/" + run["id"])).json()
        assert persisted["approval"] == result and persisted["report"] == run["report"]
        assert (await reopened.post(url, json=body, headers=AUTH)).status_code == 403
    with sqlite3.connect(tmp_path / "runs.db") as db:
        assert db.execute("SELECT decision,operator FROM audit").fetchall() == [(decision, "local_operator")]
        assert db.execute("SELECT count(*) FROM effects").fetchone()[0] == int(decision == "approve")


async def test_failed_audit_rolls_back_decision_and_effect(tmp_path):
    async with api(tmp_path) as client:
        run, _ = await investigate(client)
        url = "/api/approvals/" + run["approval"]["id"] + "/decision"
        with sqlite3.connect(tmp_path / "runs.db") as db:
            db.execute("CREATE TRIGGER broken BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT, 'disk error'); END")
        with pytest.raises(sqlite3.IntegrityError):
            await client.post(url, json={"decision": "approve"}, headers=AUTH)
        detail = (await client.get("/api/investigations/" + run["id"])).json()
        assert detail["approval"]["status"] == "pending" and detail["approval"]["effect"] is None


async def test_restart_preserves_unfinished_trace(tmp_path):
    reached = asyncio.Event()
    class Paused(MockProvider):
        async def decide(self, context, *args):
            if context["calls"]:
                reached.set()
                await asyncio.Event().wait()
            return LOGS

    async with api(tmp_path, provider=Paused()) as client:
        request = asyncio.create_task(client.post("/api/investigations", json={"scenario_id": "search-errors"}))
        await asyncio.wait_for(reached.wait(), 5)
        active = (await client.get("/api/investigations")).json()[0]
        path = "/api/investigations/" + active["id"]
        run = (await client.get(path)).json()
        assert run["status"] == "running" and run["evidence"][0]["id"] == "src-l001"
        request.cancel()
        with pytest.raises(asyncio.CancelledError):
            await request
    async with api(tmp_path) as client:
        detail = (await client.get(path)).json()
        assert detail["status"] == "interrupted" and detail["termination_reason"] == "server_restart"
        assert detail["evidence"] == run["evidence"]
        assert (await client.get(path + "/events")).json()[-1]["type"] == "interrupted"


async def test_openai_native_function_protocol_offline(tmp_path):
    responses = iter([LOGS, Decision("finish_report", None, 3), assessment()])
    def transport(req):
        assert req.url.path == "/v1/responses" and req.headers["authorization"] == "Bearer synthetic-api-key"
        payload = json.loads(req.content)
        assert "synthetic-api-key" not in req.content.decode() and TOKEN not in req.content.decode()
        assert payload["store"] is False and payload["max_output_tokens"] == 1600
        assert payload["parallel_tool_calls"] is False
        names = {s["name"] for s in payload["tools"]}
        assert names == {"get_service_metrics", "search_logs", "get_recent_deployments", "search_runbooks",
                         "get_service_dependencies", "get_incident_history", "finish_report"}
        step = next(responses)
        if step.name == "finish_report":
            assert json.loads(payload["input"])["collected_ids"] == ["src-l001"]
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "reasoning", "summary": "private provider output"},
            {"type": "function_call", "name": step.name,
             "arguments": "{" if step.arguments is None else json.dumps(step.arguments)}],
            "usage": {"total_tokens": step.tokens}})
    live = OpenAIProvider("synthetic-api-key", "test-model", httpx.MockTransport(transport))
    async with api(tmp_path, provider=live) as client:
        run, events = await investigate(client)
    assert run["provider"] == "openai" and run["metrics"]["total_tokens"] == 14
    assert any(e["type"] == "report_invalid" for e in events)
    assert run["termination_reason"] == "assessed"
    assert "private provider output" not in json.dumps([run, events])
