from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _int_or_zero
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted

TEAMS_FOR_USER_OPERATION = "get_user_teams"
TEAMS_FOR_USER_PROVENANCE = "team_members (the asker's own memberships)"

_MAX_TEAMS = 15
_FUNCTION = {1: "manager", 2: "member"}
_VISIBILITY = {0: "public", 1: "private"}

# Active memberships and pending join requests are listed separately: a
# pending request is not membership. Counted before the list is capped.
_TEAMS_QUERY = """
    SELECT t.id, t.name, t.visibility, o.name AS organisation, tm.function, tm.active,
           COUNT(*) FILTER (WHERE tm.active) OVER () AS active_total,
           COUNT(*) FILTER (WHERE NOT tm.active) OVER () AS pending_total
    FROM team_members tm
    JOIN teams t ON t.id = tm.team_id
    LEFT JOIN organisations o ON o.id = t.organisation_id
    WHERE tm.user_id = :user_id
    ORDER BY tm.active DESC, t.name ASC
    LIMIT :limit
"""


@dataclass(frozen=True)
class UserTeamEntry:
    team_id: int
    name: str
    organisation: str = ""
    visibility: str = ""
    role: str = ""
    active: bool = True


@dataclass(frozen=True)
class UserTeamsEvidence(EvidenceBase):
    """Team memberships of the authenticated user only."""

    status: DomainStatus
    user_id: int
    operation: str = TEAMS_FOR_USER_OPERATION
    teams: Tuple[UserTeamEntry, ...] = ()
    active_total: Optional[int] = None
    pending_total: Optional[int] = None
    provenance: str = TEAMS_FOR_USER_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "teams"
    _CITATION_TITLE = "User team memberships"
    _CITATION_HEADING = "user_teams"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/team.py",
        "symbol": "TeamMembers",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def _body_lines(self) -> List[str]:
        active = [entry for entry in self.teams if entry.active]
        pending = [entry for entry in self.teams if not entry.active]
        lines: List[str] = []
        if not active:
            lines.append("your_teams: none (you are not an active member of any team)")
        else:
            total = self.active_total or len(active)
            label = "your_teams (alphabetical"
            label += (
                f", showing {len(active)} of {total})"
                if total > len(active)
                else f", complete list, {total} items)"
            )
            lines.append(label + ":")
            for position, entry in enumerate(active, start=1):
                parts = [
                    f"team #{entry.team_id} {quoted(entry.name, 80)}",
                    f"you are a {entry.role}",
                ]
                if entry.organisation:
                    parts.append(f"organisation: {quoted(entry.organisation, 80)}")
                if entry.visibility:
                    parts.append(f"{entry.visibility} team")
                lines.append(f"{position}. " + " | ".join(parts))
        if self.pending_total:
            names = ", ".join(
                f"team #{e.team_id} {quoted(e.name, 60)}" for e in pending
            )
            lines.append(
                f"pending_join_requests_you_sent: {self.pending_total}"
                + (f" ({names})" if names else "")
            )
        return lines


async def get_user_teams_evidence(user_id: int, db: Any) -> UserTeamsEvidence:
    """Read-only lookup of the asker's team memberships and pending requests."""
    try:
        rows = await db.fetch_all(
            query=_TEAMS_QUERY, values={"user_id": user_id, "limit": _MAX_TEAMS}
        )
    except Exception:
        logger.exception(f"user {user_id} team membership fetch failed")
        return UserTeamsEvidence(status="UNAVAILABLE", user_id=user_id)

    entries = tuple(
        UserTeamEntry(
            team_id=_int_or_zero(_attr(row, "id")),
            name=str(_attr(row, "name") or ""),
            organisation=str(_attr(row, "organisation") or ""),
            visibility=_VISIBILITY.get(_int_or_none(_attr(row, "visibility")), ""),
            role=_FUNCTION.get(_int_or_none(_attr(row, "function")), "member"),
            active=bool(_attr(row, "active")),
        )
        for row in rows or []
        if _attr(row, "name")
    )
    first = rows[0] if rows else None
    return UserTeamsEvidence(
        status="OK",
        user_id=user_id,
        teams=entries,
        active_total=_int_or_zero(_attr(first, "active_total")) if first else 0,
        pending_total=_int_or_zero(_attr(first, "pending_total")) if first else 0,
    )
