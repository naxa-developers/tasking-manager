"""Guardrails of the domain evidence path: read-only, jurisdiction, honesty."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import pytest
from sqlalchemy import select, table, column

from chat.domain import dispatch
from chat.domain.evidence import EvidenceBase
from chat.domain.readonly import ReadOnlyViolation, check_read_only
from chat.domain.registry import Op


@dataclass(frozen=True)
class _Evidence(EvidenceBase):
    status: str
    project_id: int = 42
    operation: str = "fake"
    provenance: str = "fake"
    ids: Tuple[int, ...] = ()
    _CITATION_KIND = "fake"

    def _scope_id(self):
        return self.project_id

    def _body_lines(self):
        return ["answer: 7"]

    def project_ids(self):
        return self.ids


class _Transaction:
    def __init__(self, db, options):
        self.db, self.options = db, options

    async def start(self):
        self.db.events.append(("begin", self.options))

    async def rollback(self):
        self.db.events.append(("rollback", {}))


class _Db:
    def __init__(self, name=None):
        self.events = []
        self.name = name

    def transaction(self, **options):
        return _Transaction(self, options)

    async def fetch_one(self, query, values=None):
        return {"name": self.name}

    async def fetch_all(self, query, values=None):
        return []

    async def execute(self, query, values=None):
        self.events.append(("WRITE", {}))


def _register(monkeypatch, **fetchers):
    ops = {
        name: Op(name, "fake op", "project", (lambda f=fetcher: f))
        for name, fetcher in fetchers.items()
    }
    monkeypatch.setattr(dispatch, "OPS_BY_NAME", ops)


@pytest.mark.anyio
async def test_ops_run_in_one_read_only_transaction_with_a_savepoint_each(
    monkeypatch,
) -> None:
    async def ok(user_id, project_id, db):
        return _Evidence(status="OK")

    _register(monkeypatch, a=ok, b=ok)
    db = _Db(name="Floods")
    await dispatch.collect(7, ["a", "b"], 42, {}, db)

    assert db.events == [
        ("begin", {"readonly": True}),
        ("begin", {}),
        ("rollback", {}),
        ("begin", {}),
        ("rollback", {}),
        ("rollback", {}),
    ]


@pytest.mark.anyio
async def test_a_write_attempt_fails_the_op_closed(monkeypatch) -> None:
    async def sneaky(user_id, project_id, db):
        await db.execute("INSERT INTO notifications (user_id) VALUES (7)")
        return _Evidence(status="OK")

    _register(monkeypatch, sneaky=sneaky)
    db = _Db()
    outcome = await dispatch.collect(7, ["sneaky"], 42, {}, db)

    assert ("WRITE", {}) not in db.events
    assert outcome.block == ""
    assert outcome.status == "UNAVAILABLE"
    assert "sneaky: could not be loaded right now" in outcome.notes


@pytest.mark.anyio
async def test_evidence_naming_an_unreadable_project_is_dropped(monkeypatch) -> None:
    async def lists(user_id, project_id, db):
        return _Evidence(status="OK", ids=(1, 2))

    async def only_first(user_id, ids, db):
        return {1}

    _register(monkeypatch, lists=lists)
    monkeypatch.setattr(dispatch, "readable_project_ids", only_first)
    outcome = await dispatch.collect(7, ["lists"], 42, {}, _Db())

    assert outcome.block == ""
    assert outcome.citations == ()


@pytest.mark.anyio
async def test_not_found_and_not_allowed_read_the_same(monkeypatch) -> None:
    async def missing(user_id, project_id, db):
        return _Evidence(status="NOT_FOUND")

    async def private(user_id, project_id, db):
        return _Evidence(status="UNAUTHORIZED")

    _register(monkeypatch, x=missing)
    first = await dispatch.collect(7, ["x"], 42, {}, _Db())
    _register(monkeypatch, x=private)
    second = await dispatch.collect(7, ["x"], 42, {}, _Db())

    assert first.notes == second.notes
    assert first.block == second.block == ""


@pytest.mark.anyio
async def test_authorized_project_evidence_is_introduced_by_name_and_link(
    monkeypatch,
) -> None:
    async def ok(user_id, project_id, db):
        return _Evidence(status="OK")

    _register(monkeypatch, a=ok)
    outcome = await dispatch.collect(7, ["a"], 42, {}, _Db(name="Floods"))

    first_line = outcome.block.splitlines()[0]
    assert first_line.startswith('project: #42 "Floods" — ')
    assert first_line.endswith("/projects/42")
    assert "as_of: " in outcome.block


@pytest.mark.parametrize(
    "query",
    [
        "SELECT id FROM projects WHERE id = :id",
        "  with x AS (SELECT 1) SELECT * FROM x",
        "(SELECT 1) UNION (SELECT 2)",
        "SELECT 'insert into users' AS note",
        "SELECT updated_at, created, deleted FROM t",
        select(column("id")).select_from(table("projects")),
    ],
)
def test_plain_reads_pass(query) -> None:
    check_read_only(query)


@pytest.mark.parametrize(
    "query",
    [
        "INSERT INTO notifications (user_id) VALUES (1)",
        "UPDATE projects SET status = 0",
        "DELETE FROM tasks",
        "WITH gone AS (DELETE FROM tasks RETURNING id) SELECT * FROM gone",
        "SELECT * FROM tasks FOR UPDATE",
        "SELECT nextval('projects_id_seq')",
        "TRUNCATE tasks",
    ],
)
def test_writes_are_refused(query) -> None:
    with pytest.raises(ReadOnlyViolation):
        check_read_only(query)
