"""Provider-authored fields and application-owned report validation."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from .environment import Contract

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=80)]


class Finding(Contract):
    text: Text
    evidence_ids: list[Identifier] = Field(min_length=1, max_length=20)


class Proposal(Contract):
    action: Literal["rollback_release"]
    target: Identifier
    deployment_id: Identifier


class Assessment(Contract):
    affected_services: list[Identifier] = Field(min_length=1, max_length=10)
    observed_symptoms: list[Finding] = Field(max_length=12)
    probable_cause: Finding | None
    alternative_hypotheses: list[Text] = Field(max_length=6)
    confidence: Literal["low", "medium", "high"]
    proposed_remediation: Text | None
    proposal: Proposal | None
    limitations: list[Text] = Field(max_length=8)


def permits_rollback(proposal: Proposal, record: dict | None) -> bool:
    return bool(proposal.action == "rollback_release" and record
                and record["kind"] == "deployment" and record["id"] == proposal.deployment_id
                and record["service"] == proposal.target)


def validate_assessment(report: Assessment, services: list[str], evidence: dict) -> bool:
    findings = list(report.observed_symptoms)
    if report.probable_cause:
        findings.append(report.probable_cause)
    if not set(report.affected_services) <= set(services):
        return False
    if any(ref not in evidence for finding in findings for ref in finding.evidence_ids):
        return False
    if not report.probable_cause and (report.confidence != "low" or report.proposal):
        return False
    if report.proposal:
        return (report.proposal.target in report.affected_services
                and report.proposed_remediation is not None
                and permits_rollback(report.proposal, evidence.get(report.proposal.deployment_id)))
    return True
