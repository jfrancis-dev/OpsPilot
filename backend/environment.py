"""Load only public synthetic observations for a selected scenario."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, TypeAdapter,
    ValidationError, field_validator, model_validator,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scenario(Contract):
    id: str = Field(max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=2000)
    services: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(min_length=1, max_length=10)


class Observation(Contract):
    model_config = ConfigDict(str_max_length=600)
    id: str = Field(min_length=1, max_length=80)
    service: str = Field(min_length=1, max_length=80)
    timestamp: AwareDatetime

    @field_validator("timestamp")
    @classmethod
    def require_utc(cls, value: AwareDatetime) -> AwareDatetime:
        if value.utcoffset() != timedelta(0):
            raise ValueError("Expected a UTC timestamp")
        return value


class Metric(Observation):
    kind: Literal["metric"]
    name: str
    value: FiniteFloat
    unit: str


class Log(Observation):
    kind: Literal["log"]
    level: Literal["DEBUG", "INFO", "WARN", "ERROR"]
    message: str


class Deployment(Observation):
    kind: Literal["deployment"]
    release: str
    change: str


class Runbook(Observation):
    kind: Literal["runbook"]
    symptoms: str
    procedure: str


class Dependency(Observation):
    kind: Literal["dependency"]
    description: str
    upstream: str
    status: Literal["healthy", "degraded", "unavailable", "unknown"]


class History(Observation):
    kind: Literal["history"]
    symptoms: str
    resolution: str


Evidence = Annotated[Metric | Log | Deployment | Runbook | Dependency | History, Field(discriminator="kind")]


class Environment(Contract):
    scenario: Scenario
    observations: list[Evidence]

    @model_validator(mode="after")
    def check_sources(self) -> Self:
        ids = set()
        for record in self.observations:
            if record.id in ids or record.service not in self.scenario.services:
                raise ValueError("Duplicate evidence ID or undeclared service")
            if isinstance(record, Dependency) and record.upstream not in self.scenario.services:
                raise ValueError("Undeclared upstream")
            ids.add(record.id)
        return self


class EnvironmentError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def load_catalog() -> list[Scenario]:
    try:
        return TypeAdapter(list[Scenario]).validate_json(
            (FIXTURES / "scenarios.json").read_bytes()
        )
    except (OSError, ValidationError) as error:
        raise EnvironmentError("invalid_environment", "Observable catalog could not be loaded.") from error


def load_environment(scenario_id: str) -> Environment:
    try:
        catalog = load_catalog()
        scenario = next((item for item in catalog if item.id == scenario_id), None)
        if scenario is None:
            raise EnvironmentError("environment_unavailable", "Unknown scenario ID.")
        path = FIXTURES / "telemetry" / f"{scenario.id}.json"
        if not path.is_file():
            raise EnvironmentError("environment_unavailable", "Telemetry is unavailable for this scenario.")
        return Environment(scenario=scenario, observations=json.loads(path.read_bytes()))
    except (OSError, UnicodeError, ValidationError, json.JSONDecodeError) as error:
        raise EnvironmentError("invalid_environment", "Observable fixtures could not be loaded.") from error
