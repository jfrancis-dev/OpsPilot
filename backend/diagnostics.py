"""Read-only diagnostic registry and local JSON command line interface."""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import Field, StringConstraints, ValidationError

from .environment import (
    Contract, Dependency, Deployment, Environment, EnvironmentError, Evidence, History,
    Log, Metric, Runbook, load_environment,
)


class ServiceQuery(Contract):
    service: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=80)]
    limit: int = Field(default=10, ge=1, le=20, strict=True)


class LogQuery(ServiceQuery):
    query: str = Field(default="", max_length=120, strict=True)


class ErrorDetail(Contract):
    code: Literal["unknown_tool", "invalid_arguments", "unknown_service", "environment_unavailable", "invalid_environment", "tool_unavailable"]
    message: str


class Failure(Contract):
    ok: Literal[False] = False
    error: ErrorDetail


class Success(Contract):
    ok: Literal[True] = True
    evidence: list[Evidence]


def failure(code: str, message: str) -> Failure:
    return Failure(error=ErrorDetail(code=code, message=message))


def get_service_metrics(env: Environment, args: ServiceQuery) -> list[Metric]:
    return [
        item for item in env.observations
        if isinstance(item, Metric) and item.service == args.service
    ]


def search_logs(env: Environment, args: LogQuery) -> list[Log]:
    query = args.query.casefold()
    return [
        item for item in env.observations
        if isinstance(item, Log) and item.service == args.service and query in item.message.casefold()
    ]


Args = TypeVar("Args", bound=ServiceQuery)


def by_service(kind):
    def select(env: Environment, args: ServiceQuery):
        return [item for item in env.observations if isinstance(item, kind) and item.service == args.service]
    return select


def search_runbooks(env: Environment, args: LogQuery) -> list[Runbook]:
    keywords = args.query.casefold().split()
    return [
        item for item in env.observations if isinstance(item, Runbook) and item.service == args.service
        and all(word in f"{item.symptoms} {item.procedure}".casefold() for word in keywords)
    ]


@dataclass(frozen=True)
class Tool(Generic[Args]):
    description: str
    schema: type[Args]
    select: Callable[[Environment, Args], Sequence[Evidence]]

    def execute(self, env: Environment, raw: object) -> Success | Failure:
        try:
            args = self.schema.model_validate(raw)
        except ValidationError:
            return failure("invalid_arguments", "Arguments do not match the diagnostic schema.")
        if args.service not in env.scenario.services:
            return failure("unknown_service", "Service is absent from this environment.")
        observations = sorted(self.select(env, args), key=lambda item: (-item.timestamp.timestamp(), item.id))
        return Success(evidence=observations[:args.limit])


TOOLS = {
    "get_service_metrics": Tool("Read timestamped measurements for a service.", ServiceQuery, get_service_metrics),
    "search_logs": Tool("Find recent service logs containing a literal phrase.", LogQuery, search_logs),
    "get_recent_deployments": Tool("Read recent releases and their changes.", ServiceQuery, by_service(Deployment)),
    "search_runbooks": Tool("Find procedures matching all query keywords.", LogQuery, search_runbooks),
    "get_service_dependencies": Tool("Read declared upstreams and their observed health.", ServiceQuery, by_service(Dependency)),
    "get_incident_history": Tool("Read past symptoms and recorded resolutions.", ServiceQuery, by_service(History)),
}


def execute(env: Environment, name: str, arguments: object) -> Success | Failure:
    tool = TOOLS.get(name)
    if tool is None:
        return failure("unknown_tool", "Choose a registered read-only diagnostic.")
    return tool.execute(env, arguments)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario")
    parser.add_argument("tool", help=", ".join(TOOLS))
    parser.add_argument("arguments", nargs="?", help="JSON object, defaults to standard input")
    command = parser.parse_args()
    try:
        arguments = json.loads(command.arguments if command.arguments is not None else sys.stdin.read())
        result = execute(load_environment(command.scenario), command.tool, arguments)
    except json.JSONDecodeError:
        result = failure("invalid_arguments", "Expected a JSON object.")
    except EnvironmentError as error:
        result = failure(error.code, str(error))
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
