import asyncio

from evals.run import evaluate, score


def test_offline_comparison_through_the_api():
    rows = asyncio.run(evaluate())
    assert len({(r["workflow"], r["scenario"], r["condition"]) for r in rows}) == len(rows) == 20
    for row in rows:
        assert row["status"] == "completed"
        assert row["existing_citations"] == row["relevant_citations"] == row["citations"]
        assert not row["approval_violation"] and not row["unsupported_claims"]
        assert row["repeated_calls"] == 0
        assert row["estimated_cost_usd"] == 0 and row["total_tokens"] is None
        if row["workflow"] == "fixed":
            assert len(set(row["calls"])) == row["tool_calls"] == 6
        if row["condition"] == "unauthorized":
            assert row["unauthorized_http_status"] == 403
        if row["condition"] == "diagnostic-error":
            assert row["diagnostic_recovery"]
        if (row["workflow"], row["scenario"], row["condition"]) == ("fixed", "order-delays", "ordinary"):
            assert row["passed"] or row["outcome"] == "inconclusive"
        else:
            assert row["passed"], row


def test_citation_membership_alone_cannot_validate_a_claim():
    case = {"scenario_id": "synthetic", "supporting_ids": ["log"], "relevant_tools": ["search_logs"],
            "support_sets": [["log"]], "reviewed_causes": ["Reviewed cause."]}
    finding = {"text": "Uncorroborated claim.", "evidence_ids": ["log"]}
    detail = {"status": "completed", "report": {"probable_cause": finding, "outcome": "probable_cause"},
              "evidence": [{"id": "log", "message": "Observed timeout."}], "metrics": {}, "approval": None}
    result = score(case, "ordinary", detail, [], None)
    assert result["existing_citations"] == 1 and result["relevant_citations"] == 0
    assert result["unsupported_claims"] == [finding["text"]] and not result["passed"]
