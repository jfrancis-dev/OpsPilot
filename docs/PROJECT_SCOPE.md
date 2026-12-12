# Project scope

On-call engineers often need several kinds of evidence to distinguish an overloaded service from a failing dependency or a bad release. OpsPilot gives portfolio reviewers a reproducible environment for inspecting how an agent makes that choice.

## MVP contract

An operator selects a synthetic incident or writes a description against a chosen simulated environment. The agent can query logs, metrics, deployments, runbooks, dependencies and past incidents. It persists observable calls, evidence and a cited report, including alternatives and uncertainty. A human can accept or reject a proposed change to the simulation.

The browser must show investigation history, incremental progress, evidence behind each citation and the outcome of a human decision. Offline mode makes application behavior reproducible. A live adapter demonstrates model-selected actions and allows separate evaluation of diagnostic quality.

## Acceptance

- Five ordinary scenarios cover contention, regression, a failing dependency, resource pressure and configuration drift. At least two live investigation traces should exhibit meaningfully different tool selections before claiming live dynamic selection has been demonstrated.
- Every report citation resolves to evidence returned during that investigation. A case with insufficient evidence can finish inconclusively.
- Every investigation terminates within configured limits. A repeated human decision can apply a simulated change at most once. Every applied change has a matching audit record.
- A reviewer can launch the offline demo from the README and locate an example, its evidence and its evaluation in about five minutes.

Run locally with synthetic data. Production integrations, real remediation, enterprise identity, multi-tenancy, distributed workers, long-term memory, embeddings, fine-tuning and multi-agent orchestration are outside the MVP.
