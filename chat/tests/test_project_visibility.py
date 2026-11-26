from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.models.postgis.statuses import ProjectStatus
from backend.models.postgis.user import User as UserModel
from backend.services.project_admin_service import ProjectAdminService
from backend.services.project_service import ProjectService
from backend.services.team_service import TeamService
from backend.services.users.user_service import UserService
from chat.domain.active_projects import get_active_projects_evidence
from chat.domain.auth import readable_project_ids
from chat.domain.recommendations import get_user_recommendation_evidence

PUBLISHED = ProjectStatus.PUBLISHED.value
PUBLIC_ID = 1
PRIVATE_ID = 2


class _FakeDb:
    """Answers the visibility query from ``rows`` and the active-projects
    query from ``active``; any other query gets []."""

    def __init__(self, rows, active=()):
        self.rows = rows
        self.active = list(active)

    async def fetch_all(self, query, values=None):
        if "WITH recent" in query:
            return self.active
        if "private" in query:
            wanted = set(values["project_ids"])
            return [row for row in self.rows if row["id"] in wanted]
        return []


def _rows():
    return [
        {"id": PUBLIC_ID, "status": PUBLISHED, "private": False},
        {"id": PRIVATE_ID, "status": PUBLISHED, "private": True},
    ]


def _patch_access(monkeypatch, *, allowed: bool) -> None:
    async def no(*args, **kwargs):
        return False

    async def allowed_list(*args, **kwargs):
        return allowed

    monkeypatch.setattr(ProjectAdminService, "is_user_action_permitted_on_project", no)
    monkeypatch.setattr(ProjectService, "is_user_in_the_allowed_list", allowed_list)
    monkeypatch.setattr(TeamService, "check_team_membership", no)


@pytest.mark.anyio
async def test_private_project_is_dropped_without_access(monkeypatch) -> None:
    _patch_access(monkeypatch, allowed=False)
    readable = await readable_project_ids(7, [PUBLIC_ID, PRIVATE_ID], _FakeDb(_rows()))
    assert readable == {PUBLIC_ID}


@pytest.mark.anyio
async def test_private_project_is_kept_for_an_allowed_user(monkeypatch) -> None:
    _patch_access(monkeypatch, allowed=True)
    readable = await readable_project_ids(7, [PUBLIC_ID, PRIVATE_ID], _FakeDb(_rows()))
    assert readable == {PUBLIC_ID, PRIVATE_ID}


@pytest.mark.anyio
async def test_no_ids_skips_the_query() -> None:
    assert await readable_project_ids(7, [None, "x"], object()) == set()


@pytest.mark.anyio
async def test_active_projects_hide_private_projects(monkeypatch) -> None:
    _patch_access(monkeypatch, allowed=False)
    active = [
        {
            "id": PRIVATE_ID,
            "mapping_types": [2],
            "last_activity": None,
            "name": "secret",
        },
        {
            "id": PUBLIC_ID,
            "mapping_types": [1, 2],
            "last_activity": None,
            "name": "open",
        },
    ]
    evidence = await get_active_projects_evidence(7, _FakeDb(_rows(), active))

    assert evidence.status == "OK"
    assert [entry.project_id for entry in evidence.projects] == [PUBLIC_ID]
    # The count must not reveal that a hidden project exists either.
    assert evidence.active_total == 1
    assert evidence.projects[0].mapping_types == "roads, buildings"


@pytest.mark.anyio
async def test_active_projects_fail_closed_when_visibility_is_unknown(
    monkeypatch,
) -> None:
    class _BrokenDb:
        async def fetch_all(self, query, values=None):
            if "WITH recent" in query:
                return [
                    {"id": PRIVATE_ID, "mapping_types": None, "last_activity": None}
                ]
            raise RuntimeError("db down")

    evidence = await get_active_projects_evidence(7, _BrokenDb())
    assert evidence.status == "UNAVAILABLE"
    assert evidence.projects == ()


@pytest.mark.anyio
async def test_recommendations_hide_private_projects(monkeypatch) -> None:
    _patch_access(monkeypatch, allowed=False)

    async def fake_user(user_id, db):
        return SimpleNamespace(username="mapper")

    async def fake_recommended(username, locale, db):
        return SimpleNamespace(
            results=[
                SimpleNamespace(project_id=PUBLIC_ID, status="PUBLISHED", name="a"),
                SimpleNamespace(project_id=PRIVATE_ID, status="PUBLISHED", name="b"),
                SimpleNamespace(project_id=3, status="DRAFT", name="c"),
            ]
        )

    monkeypatch.setattr(UserModel, "get_by_id", fake_user)
    monkeypatch.setattr(UserService, "get_recommended_projects", fake_recommended)
    evidence = await get_user_recommendation_evidence(7, _FakeDb(_rows()))

    assert evidence.status == "OK"
    assert [entry.project_id for entry in evidence.projects] == [PUBLIC_ID]
