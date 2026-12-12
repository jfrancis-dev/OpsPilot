import json
from pathlib import Path
import subprocess
import sys

import pytest

from backend import environment
from backend.diagnostics import execute
from backend.environment import EnvironmentError, load_environment


@pytest.fixture
def checkout():
    return load_environment("checkout-latency")


def test_metrics_and_logs_support_same_incident(checkout):
    metrics = execute(checkout, "get_service_metrics", {"service": "checkout"})
    logs = execute(checkout, "search_logs", {"service": "checkout", "query": "ACQUIRE"})
    assert metrics.ok and logs.ok
    assert [(e.id, e.value) for e in metrics.evidence] == [
        ("chk-m002", 40), ("chk-m003", 40), ("chk-m004", 18), ("chk-m001", 22)
    ]
    assert [e.id for e in logs.evidence] == ["chk-l002"]
    assert "5000 ms" in logs.evidence[0].message
    assert all(e.service == "checkout" for e in metrics.evidence + logs.evidence)


@pytest.mark.parametrize("args", [
    {}, {"service": " "}, {"service": "checkout", "limit": 0},
    {"service": "checkout", "limit": 21}, {"service": "checkout", "limit": True},
    {"service": "checkout", "limit": "1"}, {"service": "checkout", "path": "../evals"},
    {"service": "checkout", "query": "a" * 121}, ["checkout"],
])
def test_invalid_arguments(checkout, args):
    result = execute(checkout, "search_logs", args)
    assert not result.ok and result.error.code == "invalid_arguments"


def test_registry_scope_and_empty_results(checkout):
    assert execute(checkout, "restart_service", {}).error.code == "unknown_tool"
    assert execute(checkout, "get_service_metrics", {"service": "orders"}).error.code == "unknown_service"
    assert execute(checkout, "get_service_metrics", {"service": "catalog"}).evidence == []
    assert execute(checkout, "search_logs", {"service": "checkout", "query": "disk"}).evidence == []
    assert execute(checkout, "search_logs", {"service": "checkout", "limit": 1}).evidence[0].id == "chk-l003"


@pytest.mark.parametrize("scenario", ["checkout-latency", "../evals/cases", "not-in-catalog"])
def test_missing_telemetry_or_unknown_scenario(scenario, tmp_path, monkeypatch):
    (tmp_path / "scenarios.json").write_bytes((environment.FIXTURES / "scenarios.json").read_bytes())
    monkeypatch.setattr(environment, "FIXTURES", tmp_path)
    with pytest.raises(EnvironmentError) as raised:
        load_environment(scenario)
    assert raised.value.code == "environment_unavailable"


def test_runtime_reads_only_selected_observable_files(monkeypatch):
    allowed = {environment.FIXTURES / "scenarios.json", environment.FIXTURES / "telemetry/checkout-latency.json"}
    opened = set()
    original_read = Path.read_bytes

    def checked_read(path):
        assert path in allowed
        opened.add(path)
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", checked_read)
    checkout = load_environment("checkout-latency")
    assert opened == allowed
    assert set(checkout.scenario.model_dump()) == {"id", "title", "description", "services"}
    assert "expected_cause" not in checkout.model_dump_json()


@pytest.mark.parametrize("change", ["foreign_service", "duplicate_id", "embedded_answer"])
def test_rejects_invalid_fixture(tmp_path, monkeypatch, checkout, change):
    catalog = tmp_path / "scenarios.json"
    catalog.write_text(json.dumps([checkout.scenario.model_dump()]), encoding="utf-8")
    telemetry = tmp_path / "telemetry"
    telemetry.mkdir()
    records = [item.model_dump(mode="json") for item in checkout.observations]
    if change == "foreign_service":
        records[0]["service"] = "foreign"
    elif change == "duplicate_id":
        records.append(records[0])
    else:
        records[0]["expected_cause"] = "private scoring field"
    (telemetry / "checkout-latency.json").write_text(json.dumps(records), encoding="utf-8")
    monkeypatch.setattr(environment, "FIXTURES", tmp_path)
    with pytest.raises(EnvironmentError) as raised:
        load_environment("checkout-latency")
    assert raised.value.code == "invalid_environment"


def test_answer_keys_match_catalog_and_references(checkout):
    catalog = json.loads((environment.FIXTURES / "scenarios.json").read_bytes())
    cases = json.loads((environment.FIXTURES.parent / "evals/cases.json").read_bytes())
    assert len(cases) == len(catalog) == 5
    assert {case["scenario_id"] for case in cases} == {entry["id"] for entry in catalog}
    case = next(case for case in cases if case["scenario_id"] == checkout.scenario.id)
    assert set(case["supporting_ids"]) <= {item.id for item in checkout.observations}


@pytest.mark.parametrize(("payload", "status"), [('{"service":"checkout"}', 0), ("bad JSON", 1)])
def test_cli_stdin(payload, status):
    result = subprocess.run(
        [sys.executable, "-m", "backend.diagnostics", "checkout-latency", "search_logs"],
        input=payload, text=True, capture_output=True, check=False,
    )
    assert result.returncode == status
    assert json.loads(result.stdout)["ok"] == (status == 0)


@pytest.mark.parametrize(("scenario", "tool", "arguments", "ids"), [
    ("search-errors", "get_recent_deployments", {"service": "search"}, ["src-rel001"]),
    ("identity-failures", "search_runbooks", {"service": "gateway", "query": "VALIDATOR issuer"}, ["idt-rb001"]),
    ("identity-failures", "search_runbooks", {"service": "gateway", "query": "issuer disk"}, []),
    ("order-delays", "get_service_dependencies", {"service": "orders"}, ["ord-dep001"]),
    ("worker-restarts", "get_incident_history", {"service": "image-worker", "limit": 1}, ["wrk-hist001"]),
])
def test_extended_diagnostics(scenario, tool, arguments, ids):
    result = execute(load_environment(scenario), tool, arguments)
    assert result.ok and [item.id for item in result.evidence] == ids


def test_all_observable_ids_are_unique_and_evaluator_references_exist():
    seen = set()
    for case in json.loads((environment.FIXTURES.parent / "evals/cases.json").read_bytes()):
        records = load_environment(case["scenario_id"]).observations
        ids = {item.id for item in records}
        assert case["supporting_ids"] and set(case["supporting_ids"]) <= ids
        assert not seen & ids
        seen.update(ids)
