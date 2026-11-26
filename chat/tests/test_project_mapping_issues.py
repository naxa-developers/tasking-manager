from __future__ import annotations

import datetime

import pytest

from chat.domain import project_mapping_issues as issues_op
from chat.domain.project_mapping_issues import get_project_mapping_issues_evidence
from chat.domain.registry import OPS_BY_NAME


class _FakeDb:
    def __init__(self, totals, categories=(), recent=()):
        self.totals = totals
        self.categories = list(categories)
        self.recent = list(recent)
        self.queries = []

    async def fetch_one(self, query, values=None):
        self.queries.append(query)
        return self.totals

    async def fetch_all(self, query, values=None):
        self.queries.append(query)
        return self.categories if "GROUP BY" in query else self.recent


def _authorize(monkeypatch, status="OK"):
    async def fake_authorize(user_id, project_id, db):
        return status, object() if status == "OK" else None

    monkeypatch.setattr(issues_op, "authorize_project", fake_authorize)


def test_issue_questions_route_to_mapping_issues_not_annotations() -> None:
    assert "validators flagged" in OPS_BY_NAME["project_mapping_issues"].instruction
    assert "flag" not in OPS_BY_NAME["project_annotations"].instruction.lower()


@pytest.mark.anyio
async def test_reads_validator_mapping_issues(monkeypatch) -> None:
    _authorize(monkeypatch)
    db = _FakeDb(
        totals={"issues": 7, "tasks": 3},
        categories=[
            {"category": "Missed features", "issues": 5, "tasks": 2},
            {"category": "Feature geometry", "issues": 2, "tasks": 1},
        ],
        recent=[
            {
                "task_id": 12,
                "category": "Missed features",
                "count": 3,
                "action_date": datetime.datetime(2026, 11, 20, 9, 30),
            }
        ],
    )

    evidence = await get_project_mapping_issues_evidence(7, 42, db)

    assert all("task_mapping_issues" in query for query in db.queries)
    assert all("task_annotations" not in query for query in db.queries)
    assert evidence.status == "OK"
    body = evidence._body_lines()
    assert body[0].startswith(
        "mapping_issues_recorded_by_validators: 7 issues on 3 tasks (history"
    )
    assert "1. Missed features: 5 issues on 2 tasks" in body
    assert "1. task #12 | Missed features | 3 issues | 2026-11-20" in body


@pytest.mark.anyio
async def test_project_without_issues_says_none(monkeypatch) -> None:
    _authorize(monkeypatch)
    evidence = await get_project_mapping_issues_evidence(
        7, 42, _FakeDb(totals={"issues": 0, "tasks": 0})
    )
    assert evidence._body_lines() == ["mapping_issues: none recorded by validators"]


@pytest.mark.anyio
async def test_unreadable_project_is_not_queried(monkeypatch) -> None:
    _authorize(monkeypatch, status="UNAUTHORIZED")
    db = _FakeDb(totals={"issues": 9, "tasks": 9})

    evidence = await get_project_mapping_issues_evidence(7, 42, db)

    assert evidence.status == "UNAUTHORIZED"
    assert db.queries == []
    assert evidence.to_prompt_block() == ""
