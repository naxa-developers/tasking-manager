from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _int_or_zero
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted

TEAMS_OPERATION = "get_project_teams"
TEAMS_PROVENANCE = "project_teams + teams"

_MAX_TEAMS = 20
_PUBLIC = 0

# What each project role lets the team's members do (TeamRoles).
_ROLE_LABELS = {
    -1: "read only",
    0: "can map",
    1: "can map and validate",
    2: "manages the project",
}

# Member counts only for public teams: a private team's size is not shown to
# people outside it, matching TM's team pages.
_TEAMS_QUERY = """
    SELECT pt.team_id, t.name AS team_name, pt.role, t.visibility,
           CASE WHEN t.visibility = :public THEN (
               SELECT COUNT(*) FROM team_members tm
               WHERE tm.team_id = t.id AND tm.active = true
           ) END AS active_members
    FROM project_teams pt
    JOIN teams t ON t.id = pt.team_id
    WHERE pt.project_id = :project_id
    ORDER BY pt.role DESC, t.name ASC
"""


@dataclass(frozen=True)
class ProjectTeamEntry:
    team_id: int
    team_name: str
    role: str
    visibility: Optional[str] = None
    active_members: Optional[int] = None


@dataclass(frozen=True)
class ProjectTeamsEvidence(EvidenceBase):
    """The teams assigned to one project and what each may do there."""

    status: DomainStatus
    project_id: int
    operation: str = TEAMS_OPERATION
    teams: tuple[ProjectTeamEntry, ...] = ()
    provenance: str = TEAMS_PROVENANCE

    _CITATION_KIND = "teams"
    _CITATION_TITLE = "Project {id} live teams"
    _CITATION_HEADING = "project_teams"
    _CITATION_SOURCE = {
        "path": "backend/services/team_service.py",
        "symbol": "TeamService.get_project_teams_as_dto",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        if not self.teams:
            return [
                "teams_assigned_to_project: none (anyone allowed by the project settings can contribute)"
            ]
        lines = [f"teams_assigned_to_project ({len(self.teams)}):"]
        for position, entry in enumerate(self.teams[:_MAX_TEAMS], start=1):
            parts = [f"team #{entry.team_id} {quoted(entry.team_name, 80)}", entry.role]
            if entry.visibility:
                parts.append(entry.visibility)
            if entry.active_members is not None:
                parts.append(f"{entry.active_members} active members")
            lines.append(f"{position}. " + " | ".join(parts))
        return lines


async def get_project_teams_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectTeamsEvidence:
    """Authorized read-only fetch of a project's teams and their roles."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectTeamsEvidence(status=status, project_id=project_id)

    try:
        rows = await db.fetch_all(
            query=_TEAMS_QUERY, values={"project_id": project_id, "public": _PUBLIC}
        )
    except Exception:
        logger.exception(f"project {project_id} teams fetch failed")
        return ProjectTeamsEvidence(status="UNAVAILABLE", project_id=project_id)

    entries = tuple(
        ProjectTeamEntry(
            team_id=_int_or_zero(_attr(row, "team_id")),
            team_name=str(_attr(row, "team_name")),
            role=_ROLE_LABELS.get(_int_or_none(_attr(row, "role")), "unknown role"),
            visibility=(
                "public team"
                if _int_or_none(_attr(row, "visibility")) == _PUBLIC
                else "private team"
            ),
            active_members=_int_or_none(_attr(row, "active_members")),
        )
        for row in rows or []
        if _attr(row, "team_name")
    )
    return ProjectTeamsEvidence(status="OK", project_id=project_id, teams=entries)
