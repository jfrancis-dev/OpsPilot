"""Durable local investigation and approval transactions."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from .assessment import Proposal, permits_rollback


def now():
    return datetime.now(UTC).isoformat()


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def transaction(self, write=False):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        finally:
            db.close()  # SQLite rolls back an uncommitted transaction.

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction(write=True) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS investigations (
                    id TEXT PRIMARY KEY, scenario_id TEXT NOT NULL, title TEXT NOT NULL, incident TEXT NOT NULL,
                    provider TEXT NOT NULL, status TEXT NOT NULL, started_at TEXT NOT NULL, ended_at TEXT,
                    termination_reason TEXT, metrics TEXT NOT NULL DEFAULT '{}', report TEXT);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY, investigation_id TEXT NOT NULL REFERENCES investigations,
                    type TEXT NOT NULL, timestamp TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS events_by_run ON events(investigation_id, id);
                CREATE TABLE IF NOT EXISTS evidence (
                    investigation_id TEXT NOT NULL REFERENCES investigations, id TEXT NOT NULL,
                    tool TEXT NOT NULL, record TEXT NOT NULL, PRIMARY KEY(investigation_id, id));
                CREATE TABLE IF NOT EXISTS approvals (
                    id TEXT PRIMARY KEY, investigation_id TEXT UNIQUE NOT NULL REFERENCES investigations,
                    action TEXT NOT NULL, target TEXT NOT NULL, deployment_id TEXT NOT NULL,
                    status TEXT NOT NULL, decided_by TEXT, decided_at TEXT);
                CREATE TABLE IF NOT EXISTS effects (
                    approval_id TEXT PRIMARY KEY REFERENCES approvals, action TEXT NOT NULL,
                    target TEXT NOT NULL, release TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit (
                    approval_id TEXT PRIMARY KEY REFERENCES approvals, decision TEXT NOT NULL,
                    operator TEXT NOT NULL, timestamp TEXT NOT NULL);
            """)
        with self.transaction(write=True) as db:
            for row in db.execute("SELECT id FROM investigations WHERE status IN ('queued', 'running')").fetchall():
                db.execute("""UPDATE investigations SET status='interrupted', termination_reason='server_restart',
                              ended_at=? WHERE id=?""", (now(), row["id"]))
                self._event(db, row["id"], "interrupted", {"reason": "server_restart"})

    @staticmethod
    def _event(db, run, kind, payload):
        db.execute("INSERT INTO events(investigation_id,type,timestamp,payload) VALUES(?,?,?,?)",
                   (run, kind, now(), json.dumps(payload)))

    def create(self, scenario, incident, provider):
        run = str(uuid4())
        with self.transaction(write=True) as db:
            db.execute("""INSERT INTO investigations(id,scenario_id,title,incident,provider,status,started_at)
                          VALUES(?,?,?,?,?,'queued',?)""", (run, scenario.id, scenario.title, incident, provider, now()))
            self._event(db, run, "queued", {})
        return run

    def start(self, run):
        with self.transaction(write=True) as db:
            db.execute("UPDATE investigations SET status='running' WHERE id=?", (run,))
            self._event(db, run, "running", {})

    def event(self, run, kind, **payload):
        with self.transaction(write=True) as db:
            self._event(db, run, kind, payload)

    def tool_result(self, run, call, name, result):
        with self.transaction(write=True) as db:
            payload = {"call_id": call, "tool": name, "ok": result.ok}
            if result.ok:
                for item in result.evidence:
                    db.execute("INSERT INTO evidence VALUES(?,?,?,?) ON CONFLICT(investigation_id,id) DO NOTHING",
                               (run, item.id, name, item.model_dump_json()))
                payload["evidence_ids"] = [item.id for item in result.evidence]
            else:
                payload["error"] = result.error.model_dump()
            self._event(db, run, "tool_result", payload)
        return payload

    def finish(self, run, status, reason, metrics, report=None, proposal=None):
        with self.transaction(write=True) as db:
            if proposal:
                db.execute("""INSERT INTO approvals(id,investigation_id,action,target,deployment_id,status)
                              VALUES(?,?,?,?,?,'pending')""",
                           (str(uuid4()), run, proposal.action, proposal.target, proposal.deployment_id))
            db.execute("""UPDATE investigations SET status=?, termination_reason=?, metrics=?, report=?,
                          ended_at=? WHERE id=?""",
                       (status, reason, json.dumps(metrics), json.dumps(report), now(), run))
            self._event(db, run, status, {"reason": reason})

    def recent(self):
        with self.transaction() as db:
            return [dict(r) for r in db.execute(
                "SELECT id,title,status,started_at FROM investigations ORDER BY started_at DESC,id LIMIT 100")]

    @staticmethod
    def _approval(db, row):
        if row is None:
            return None
        effect = db.execute("SELECT action,target,release FROM effects WHERE approval_id=?", (row["id"],)).fetchone()
        return {**dict(row), "effect": dict(effect) if effect else None}

    def detail(self, run):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM investigations WHERE id=?", (run,)).fetchone()
            if row is None:
                raise KeyError(run)
            detail = dict(row)
            detail["metrics"] = json.loads(row["metrics"])
            detail["report"] = json.loads(row["report"]) if row["report"] else None
            detail["evidence"] = [json.loads(r[0]) for r in db.execute(
                "SELECT record FROM evidence WHERE investigation_id=? ORDER BY id", (run,))]
            detail["approval"] = self._approval(db, db.execute(
                "SELECT * FROM approvals WHERE investigation_id=?", (run,)).fetchone())
            return detail

    def events(self, run, after):
        with self.transaction() as db:
            if not db.execute("SELECT 1 FROM investigations WHERE id=?", (run,)).fetchone():
                raise KeyError(run)
            return [{**dict(r), "payload": json.loads(r["payload"])} for r in db.execute(
                "SELECT id,type,timestamp,payload FROM events WHERE investigation_id=? AND id>? ORDER BY id",
                (run, after))]

    def decide(self, approval_id, decision):
        with self.transaction(write=True) as db:
            row = db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
            if row is None:
                raise KeyError(approval_id)
            status = {"approve": "approved", "reject": "rejected"}[decision]
            if row["status"] == status:
                return self._approval(db, row)
            if row["status"] != "pending":
                raise Conflict("Proposal already decided.")
            record = db.execute("SELECT record FROM evidence WHERE investigation_id=? AND id=?",
                                (row["investigation_id"], row["deployment_id"])).fetchone()
            observation = json.loads(record[0]) if record else None
            if row["action"] != "rollback_release" or not permits_rollback(
                Proposal(action=row["action"], target=row["target"], deployment_id=row["deployment_id"]), observation
            ):
                raise Conflict("Stored proposal is invalid.")
            stamp = now()
            if status == "approved":
                db.execute("INSERT INTO effects VALUES(?,?,?,?)",
                           (approval_id, row["action"], row["target"], observation["release"]))
            db.execute("UPDATE approvals SET status=?,decided_by='local_operator',decided_at=? WHERE id=?",
                       (status, stamp, approval_id))
            db.execute("INSERT INTO audit VALUES(?,?,'local_operator',?)", (approval_id, decision, stamp))
            self._event(db, row["investigation_id"], "approval_decided", {"approval_id": approval_id, "status": status})
            return self._approval(db, db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone())
