from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.project_entries import (
    ProjectEntry,
    entry_from_dto,
    render_project_entries,
)

ORG_PROJECTS_OPERATION = "get_user_org_projects"
ORG_PROJECTS_PROVENANCE = (
    "Organisation.get_organisations_managed_by_user + "
    "ProjectSearchService.search_projects"
)

_MAX_ORGS = 3
_MAX_PROJECTS_PER_ORG = 5

# TM has no organisation membership for mappers: someone who manages no
# organisation belongs to one through the teams they are an active member of.
_TEAM_ORGANISATIONS_QUERY = """
    SELECT DISTINCT o.name
    FROM team_members tm
    JOIN teams t ON t.id = tm.team_id
    JOIN organisations o ON o.id = t.organisation_id
    WHERE tm.user_id = :user_id AND tm.active = true
    ORDER BY o.name
"""


@dataclass(frozen=True)
class OrgProjectGroup:
    organisation: str
    total_projects: Optional[int] = None
    projects: Tuple[ProjectEntry, ...] = ()
    # The search failed: the count is unknown, not zero.
    unavailable: bool = False


@dataclass(frozen=True)
class UserOrgProjectsEvidence(EvidenceBase):
    """Projects running under the organisations the asker manages."""

    status: DomainStatus
    user_id: int
    operation: str = ORG_PROJECTS_OPERATION
    groups: Tuple[OrgProjectGroup, ...] = ()
    organisations_total: Optional[int] = None
    # "managed": organisations the asker manages; "teams": the organisations
    # of the teams they are an active member of (they manage none).
    relation: str = "managed"
    provenance: str = ORG_PROJECTS_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "org_projects"
    _CITATION_TITLE = "Projects run by user {id}'s organisations"
    _CITATION_HEADING = "user_org_projects"
    _CITATION_SOURCE = {
        "path": "backend/services/organisation_service.py",
        "symbol": "OrganisationService.get_organisations_managed_by_user",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def project_ids(self) -> Tuple[int, ...]:
        return tuple(
            entry.project_id
            for group in self.groups
            for entry in group.projects
            if isinstance(entry.project_id, int)
        )

    def _body_lines(self) -> List[str]:
        if not self.groups:
            return [
                "organisations_managed_by_you: none (the asker does not manage any organisation)",
                "organisations_of_your_teams: none (the asker is not an active member of any team)",
                "published_projects_of_your_organisations: none",
            ]
        total = self.organisations_total or len(self.groups)
        if self.relation == "teams":
            label = (
                f"organisations_of_your_teams: {total} (the asker manages no "
                "organisation; these are the organisations of the teams they are "
                "an active member of)"
            )
        else:
            label = f"organisations_managed_by_you: {total}"
        if total > len(self.groups):
            label += f" (showing the first {len(self.groups)})"
        lines = [label]
        for group in self.groups[:_MAX_ORGS]:
            name = quoted(group.organisation, 80)
            if group.unavailable:
                lines.append(
                    f"organisation: {name} | published_projects: could not be loaded right now"
                )
                continue
            count = (
                group.total_projects
                if group.total_projects is not None
                else len(group.projects)
            )
            line = f"organisation: {name} | published_projects: {count}"
            if count > len(group.projects):
                line += f" (showing {len(group.projects)})"
            lines.append(line)
            lines.extend(
                render_project_entries(group.projects, limit=_MAX_PROJECTS_PER_ORG)
            )
        return lines


async def get_user_org_projects_evidence(
    user_id: int, db: Any
) -> UserOrgProjectsEvidence:
    """Read-only listing of the asker's managed-organisation projects."""
    try:
        from backend.models.postgis.organisation import Organisation
        from backend.models.postgis.user import User as UserModel

        user = await UserModel.get_by_id(user_id, db)
        if user is None:
            return UserOrgProjectsEvidence(status="NOT_FOUND", user_id=user_id)

        orgs = await Organisation.get_organisations_managed_by_user(user_id, db)
        names: List[str] = []
        for org in orgs or []:
            name = _attr(org, "name")
            if name and str(name) not in names:
                names.append(str(name))
        relation = "managed"
        if not names:
            relation = "teams"
            rows = await db.fetch_all(
                query=_TEAM_ORGANISATIONS_QUERY, values={"user_id": user_id}
            )
            names = [
                str(_attr(row, "name")) for row in rows or [] if _attr(row, "name")
            ]
        organisations_total = len(names)
        names = names[:_MAX_ORGS]
        if not names:
            return UserOrgProjectsEvidence(status="OK", user_id=user_id, groups=())

        from backend.models.dtos.project_dto import ProjectSearchDTO
        from backend.services.project_search_service import ProjectSearchService

        groups: List[OrgProjectGroup] = []
        for name in names:
            try:
                search = ProjectSearchDTO(
                    preferred_locale="en",
                    page=1,
                    omit_map_results=True,
                    organisation_name=name,
                )
                results = await ProjectSearchService.search_projects(search, user, db)
                total = _attr(_attr(results, "pagination"), "total")
                entries = tuple(
                    entry_from_dto(dto)
                    for dto in (_attr(results, "results") or [])[:_MAX_PROJECTS_PER_ORG]
                )
                groups.append(
                    OrgProjectGroup(
                        organisation=name,
                        total_projects=(
                            int(total) if total is not None else len(entries)
                        ),
                        projects=entries,
                    )
                )
            except Exception as exc:
                from backend.exceptions import NotFound

                if isinstance(exc, NotFound):
                    # The search's way of saying "no matching projects".
                    groups.append(OrgProjectGroup(organisation=name, total_projects=0))
                else:
                    logger.exception(f"organisation {name!r} project search failed")
                    groups.append(OrgProjectGroup(organisation=name, unavailable=True))
        return UserOrgProjectsEvidence(
            status="OK",
            user_id=user_id,
            groups=tuple(groups),
            organisations_total=organisations_total,
            relation=relation,
        )
    except Exception:
        logger.exception(f"user {user_id} organisation projects fetch failed")
        return UserOrgProjectsEvidence(status="UNAVAILABLE", user_id=user_id)
