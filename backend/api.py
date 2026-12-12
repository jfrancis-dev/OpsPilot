"""Local JSON API. Launch one Uvicorn worker using the create_app factory."""

import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, StringConstraints

from .diagnostics import execute
from .environment import Contract, EnvironmentError, load_catalog, load_environment
from .investigation import Limits, investigate
from .providers import MockProvider, OpenAIProvider
from .store import Conflict, Store


class Intake(Contract):
    scenario_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    incident: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)] | None = None


class DecisionBody(Contract):
    decision: Literal["approve", "reject"]


def create_app(*, db_path=None, provider=None, operator_token=None, executor=execute, limits=Limits()):
    store = Store(db_path or os.getenv("OPSPILOT_DB", ".opspilot/runs.sqlite3"))
    if operator_token is None:
        operator_token = os.getenv("OPSPILOT_OPERATOR_TOKEN", "")
    if provider is None:
        mode = os.getenv("OPSPILOT_PROVIDER", "mock")
        if mode == "openai":
            provider = OpenAIProvider(os.getenv("OPENAI_API_KEY", ""), os.getenv("OPSPILOT_MODEL", "gpt-5.4-mini"))
        elif mode == "mock":
            provider = MockProvider()
        else:
            raise ValueError("OPSPILOT_PROVIDER must be mock or openai.")

    @asynccontextmanager
    async def lifespan(app):
        store.initialize()
        yield

    app = FastAPI(title="OpsPilot", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        return JSONResponse({"detail": "Request does not match the API schema."}, status_code=422)

    @app.exception_handler(EnvironmentError)
    async def environment_error(request: Request, error: EnvironmentError):
        return JSONResponse({"detail": str(error)}, status_code=404 if error.code == "environment_unavailable" else 503)

    @app.get("/api/scenarios")
    def scenarios():
        return load_catalog()

    @app.post("/api/investigations", status_code=202)
    def create(body: Intake, background: BackgroundTasks):
        env = load_environment(body.scenario_id)
        incident = body.incident or env.scenario.description
        run = store.create(env.scenario, incident, provider.mode)
        background.add_task(investigate, store, run, env, incident, provider, executor, limits)
        return {"id": run, "status": "queued"}

    @app.get("/api/investigations")
    def recent():
        return store.recent()

    @app.get("/api/investigations/{run}")
    def detail(run: str):
        try:
            return store.detail(run)
        except KeyError:
            raise HTTPException(404, "Unknown investigation.")

    @app.get("/api/investigations/{run}/events")
    def events(run: str, after: Annotated[int, Query(ge=0, le=2**63-1)] = 0):
        try:
            return store.events(run, after)
        except KeyError:
            raise HTTPException(404, "Unknown investigation.")

    @app.post("/api/approvals/{approval_id}/decision")
    def decide(approval_id: str, body: DecisionBody, authorization: Annotated[str | None, Header()] = None):
        if not operator_token or not hmac.compare_digest(
            (authorization or "").encode(), f"Bearer {operator_token}".encode()
        ):
            raise HTTPException(403, "Local operator authorization required.")
        try:
            return store.decide(approval_id, body.decision)
        except KeyError:
            raise HTTPException(404, "Unknown approval.")
        except Conflict as error:
            raise HTTPException(409, str(error))

    dashboard = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if (dashboard / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dashboard, html=True), name="dashboard")
    return app
