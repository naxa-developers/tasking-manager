from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _int_or_zero
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.links import team_url

TEAM_OPERATION = "get_team_detail"
TEAM_PROVENANCE = "teams + team_members (active members only)"

# Per-op prompt-size guard for the member list.
_MAX_MEMBERS = 20

_VISIBILITY = {0: "public", 1: "private"}
_JOIN_METHOD = {0: "anyone can join", 1: "join by request", 2: "by invitation only"}
_FUNCTION = {1: "manager", 2: "member"}
_PUBLIC = 0
_ADMIN_ROLE = 1

_TEAM_QUERY = """
    SELECT t.id, t.name, t.description, t.join_method, t.visibility,
           t.organisation_id, o.name AS organisation
    FROM teams t
    LEFT JOIN organisations o ON o.id = t.organisation_id
    WHERE t.id = :team_id
"""

# The asker's relationship to the team and its organisation, in one round trip.
_ACCESS_QUERY = """
    SELECT
        EXISTS (SELECT 1 FROM team_members
                WHERE team_id = :team_id AND user_id = :user_id AND active = true)
            AS active_member,
        EXISTS (SELECT 1 FROM team_members
                WHERE team_id = :team_id AND user_id = :user_id AND active = true
                  AND function = 1) AS team_manager,
        EXISTS (SELECT 1 FROM organisation_managers
                WHERE organisation_id = :organisation_id AND user_id = :user_id)
            AS org_manager,
        EXISTS (SELECT 1 FROM users WHERE id = :user_id AND role = :admin_role)
            AS admin
"""

_MEMBER_COUNT_QUERY = """
    SELECT COUNT(*) FILTER (WHERE active = true) AS active,
           COUNT(*) FILTER (WHERE active = false) AS pending
    FROM team_members WHERE team_id = :team_id
"""

_MEMBERS_QUERY = """
    SELECT u.username, tm.function
    FROM team_members tm
    JOIN users u ON u.id = tm.user_id
    WHERE tm.team_id = :team_id AND tm.active = true
    ORDER BY tm.function ASC, u.username ASC
    LIMIT :limit
"""


@dataclass(frozen=True)
class TeamMember:
    username: str
    function: Optional[str] = None


@dataclass(frozen=True)
class TeamDetailEvidence(EvidenceBase):
    """One team the asker may see: organisation, visibility, active members."""

    status: DomainStatus
    team_id: int
    operation: str = TEAM_OPERATION
    name: Optional[str] = None
    organisation: Optional[str] = None
    visibility: Optional[str] = None
    join_method: Optional[str] = None
    description: Optional[str] = None
    members_total: Optional[int] = None
    members: Tuple[TeamMember, ...] = ()
    pending_join_requests: Optional[int] = None
    provenance: str = TEAM_PROVENANCE

    _CONTEXT_FIELD = "team_id"
    _CONTEXT_LABEL = "team"
    _CITATION_SCOPE = "team"
    _CITATION_KIND = "team"
    _CITATION_TITLE = "Team {id}"
    _CITATION_HEADING = "team_detail"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/team.py",
        "symbol": "Team, TeamMembers",
    }

    def _scope_id(self) -> Any:
        return self.team_id

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.name:
            lines.append(f"team_name: {quoted(self.name, 80)}")
        lines.append(f"team_page: {team_url(self.team_id)}")
        if self.organisation:
            lines.append(f"organisation: {quoted(self.organisation, 80)}")
        if self.visibility:
            lines.append(f"visibility: {self.visibility}")
        if self.join_method:
            lines.append(f"join_method: {self.join_method}")
        if self.description:
            lines.append(f"description: {quoted(self.description, 240)}")
        if self.members:
            label = "active_members (managers first"
            if self.members_total is not None and self.members_total > len(
                self.members
            ):
                label += f", showing {len(self.members)} of {self.members_total})"
            else:
                label += f", complete list, {len(self.members)} items)"
            lines.append(label + ":")
            lines.extend(
                f"{position}. {quoted(member.username, 80)}"
                + (f" | {member.function}" if member.function else "")
                for position, member in enumerate(self.members, start=1)
            )
        elif self.members_total == 0:
            lines.append("active_members: none")
        if self.pending_join_requests is not None:
            lines.append(
                f"pending_join_requests: {self.pending_join_requests} "
                "(shown because you manage this team)"
            )
        return lines


async def get_team_detail_evidence(
    user_id: int, project_id: Any, db: Any, filters: Optional[dict] = None
) -> TeamDetailEvidence:
    """Read-only team details, visible under TM's team visibility rule.

    A public team is visible to anyone. A private team is visible to its active
    members, managers of its organisation and admins; for anyone else it does
    not exist (the same answer as an unknown id). Only active members are
    listed: a pending join request is not membership.
    """
    raw = (filters or {}).get("team_id")
    try:
        team_id = int(raw) if raw is not None else 0
    except (TypeError, ValueError):
        team_id = 0
    if team_id <= 0:
        return TeamDetailEvidence(status="NOT_FOUND", team_id=0)

    try:
        team = await db.fetch_one(query=_TEAM_QUERY, values={"team_id": team_id})
        if team is None:
            return TeamDetailEvidence(status="NOT_FOUND", team_id=team_id)
        access = await db.fetch_one(
            query=_ACCESS_QUERY,
            values={
                "team_id": team_id,
                "user_id": user_id,
                "organisation_id": _attr(team, "organisation_id"),
                "admin_role": _ADMIN_ROLE,
            },
        )
        is_public = _int_or_none(_attr(team, "visibility")) == _PUBLIC
        is_member = bool(_attr(access, "active_member"))
        can_manage = bool(
            _attr(access, "team_manager")
            or _attr(access, "org_manager")
            or _attr(access, "admin")
        )
        if not (is_public or is_member or can_manage):
            # Indistinguishable from an unknown team id on purpose.
            return TeamDetailEvidence(status="NOT_FOUND", team_id=team_id)

        counts = await db.fetch_one(
            query=_MEMBER_COUNT_QUERY, values={"team_id": team_id}
        )
        rows = await db.fetch_all(
            query=_MEMBERS_QUERY, values={"team_id": team_id, "limit": _MAX_MEMBERS}
        )
    except Exception:
        logger.exception(f"team {team_id} detail fetch failed")
        return TeamDetailEvidence(status="UNAVAILABLE", team_id=team_id)

    members = tuple(
        TeamMember(
            username=str(_attr(row, "username")),
            function=_FUNCTION.get(_int_or_none(_attr(row, "function"))),
        )
        for row in rows or []
        if _attr(row, "username")
    )
    return TeamDetailEvidence(
        status="OK",
        team_id=team_id,
        name=_attr(team, "name"),
        organisation=_attr(team, "organisation"),
        visibility=_VISIBILITY.get(_int_or_none(_attr(team, "visibility"))),
        join_method=_JOIN_METHOD.get(_int_or_none(_attr(team, "join_method"))),
        description=_attr(team, "description"),
        members_total=_int_or_zero(_attr(counts, "active")),
        members=members,
        pending_join_requests=(
            _int_or_zero(_attr(counts, "pending")) if can_manage else None
        ),
    )
