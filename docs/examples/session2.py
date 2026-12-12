"""Replay the frontend flow against the local API and print its JSON exchange."""

import json
import os
import time
from getpass import getpass

import httpx


def replay(client, token):
    def read(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()

    intake = {"scenario_id": "search-errors"}
    accepted = read("POST", "/api/investigations", json=intake)
    path = "/api/investigations/" + accepted["id"]
    events = []
    after = 0
    deadline = time.monotonic() + 100
    while time.monotonic() < deadline:
        batch = read("GET", path + "/events", params={"after": after})
        events.extend(batch)
        if batch:
            after = batch[-1]["id"]
        detail = read("GET", path)
        if detail["status"] in {"completed", "failed", "interrupted"}:
            events.extend(read("GET", path + "/events", params={"after": after}))
            break
        time.sleep(0.2)
    else:
        raise RuntimeError("Investigation did not reach a terminal state.")
    approval = detail["approval"]
    if not approval or approval["status"] != "pending":
        raise RuntimeError(f"Expected a pending search rollback. Run ended with {detail['termination_reason']}.")
    decision_path = "/api/approvals/" + approval["id"] + "/decision"
    decision = read("POST", decision_path, headers={"Authorization": f"Bearer {token}"},
                    json={"decision": "approve"})
    trailing = read("GET", path + "/events", params={"after": events[-1]["id"]})
    return {"intake": intake, "accepted": accepted, "events": events, "detail": detail,
            "decision": decision, "events_after_decision": trailing}


if __name__ == "__main__":
    token = os.getenv("OPSPILOT_OPERATOR_TOKEN") or getpass("Local operator token: ")
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10, trust_env=False) as client:
        print(json.dumps(replay(client, token), indent=2))
