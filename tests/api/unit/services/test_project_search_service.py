from datetime import date

import pytest
from backend.models.dtos.project_dto import ProjectSearchDTO
from backend.models.postgis.statuses import ProjectDifficulty, ProjectStatus
from backend.services.project_search_service import ProjectSearchService
from tests.api.helpers.test_helpers import create_canned_project


class _CapturingDb:
    """Records the queries a search runs; returns no rows."""

    def __init__(self):
        self.calls = []

    async def fetch_val(self, query, values=None):
        self.calls.append((query, values))
        return 0

    async def fetch_all(self, query, values=None):
        self.calls.append((query, values))
        return []


@pytest.mark.anyio
async def test_private_project_visibility_ignores_pending_team_requests():
    """A pending join request (team_members.active = false) is not membership."""
    from types import SimpleNamespace

    from backend.models.postgis.statuses import TeamRoles, UserRole

    db = _CapturingDb()
    user = SimpleNamespace(id=7, role=UserRole.MAPPER.value)

    await ProjectSearchService.create_search_query(db, user)

    team_query, team_values = db.calls[0]
    assert "tm.active = true" in team_query
    assert "pt.role = ANY(:team_roles)" in team_query
    assert sorted(team_values["team_roles"]) == sorted(
        [
            TeamRoles.MAPPER.value,
            TeamRoles.VALIDATOR.value,
            TeamRoles.PROJECT_MANAGER.value,
        ]
    )


@pytest.mark.anyio
async def test_due_date_window_bounds_both_ends():
    db = _CapturingDb()
    search_dto = ProjectSearchDTO(
        page=1,
        omit_map_results=True,
        due_date_gte="2026-11-25",
        due_date_lte="2026-12-09",
    )

    await ProjectSearchService._filter_projects(search_dto, None, db)

    assert db.calls  # the count query and the page query
    for query, values in db.calls:
        assert "p.due_date >= :due_date_gte" in query
        assert "p.due_date <= :due_date_lte" in query
        assert values["due_date_gte"] == date(2026, 11, 25)
        assert values["due_date_lte"] == date(2026, 12, 9)


@pytest.mark.anyio
class TestProjectService:
    @pytest.fixture(autouse=True)
    async def setup_test_data(self, db_connection_fixture, request):
        assert db_connection_fixture is not None, "Database connection is not available"

        request.cls.db = db_connection_fixture
        (
            request.cls.test_project,
            request.cls.test_user,
            request.cls.project_id,
        ) = await create_canned_project(db_connection_fixture)

        # Update test project properties
        await db_connection_fixture.execute(
            """
            UPDATE projects SET difficulty = :difficulty, status = :status WHERE id = :id
            """,
            {
                "difficulty": ProjectDifficulty.EASY.value,
                "status": ProjectStatus.PUBLISHED.value,
                "id": self.project_id,
            },
        )

    async def test_project_search_returns_results(self):
        # Arrange
        search_dto = ProjectSearchDTO(
            difficulty="EASY",
            project_statuses=["PUBLISHED"],
            order_by="priority",
            order_by_type="DESC",
            page=1,
        )

        # Act
        project_search_dto = await ProjectSearchService.search_projects(
            search_dto, self.test_user, self.db
        )

        # Assert
        assert project_search_dto is not None
        assert len(project_search_dto.results) > 0
        assert any(p.project_id == self.project_id for p in project_search_dto.results)

    async def test_projects_can_be_searched_without_account_map(self):
        # Arrange
        search_dto = ProjectSearchDTO(
            difficulty="EASY",
            project_statuses=["PUBLISHED"],
            order_by="priority",
            order_by_type="DESC",
            action="validate",
            page=1,
        )

        # Act
        project_search_dto = await ProjectSearchService.search_projects(
            search_dto, None, self.db
        )

        # Assert
        assert project_search_dto is not None
        assert len(project_search_dto.results) > 0
        assert any(p.project_id == self.project_id for p in project_search_dto.results)

    async def test_projects_can_be_searched_without_account_validate(self):
        # Arrange
        search_dto = ProjectSearchDTO(
            difficulty="EASY",
            project_statuses=["PUBLISHED"],
            order_by="priority",
            order_by_type="DESC",
            action="validate",
            page=1,
        )

        # Act
        project_search_dto = await ProjectSearchService.search_projects(
            search_dto, None, self.db
        )

        # Assert
        assert project_search_dto is not None
        assert len(project_search_dto.results) > 0
        assert any(p.project_id == self.project_id for p in project_search_dto.results)
