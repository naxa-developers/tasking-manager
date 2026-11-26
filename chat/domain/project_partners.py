from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _iso_day
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted

PARTNERS_OPERATION = "get_project_partners"
PARTNERS_PROVENANCE = "project_partnerships + partners"

_MAX_PARTNERS = 20

# One join instead of a partner lookup per row, oldest partnership first.
_PARTNERS_QUERY = """
    SELECT pp.partner_id, pa.name, pp.started_on, pp.ended_on
    FROM project_partnerships pp
    LEFT JOIN partners pa ON pa.id = pp.partner_id
    WHERE pp.project_id = :project_id
    ORDER BY pp.started_on ASC NULLS LAST, pp.partner_id ASC
"""


@dataclass(frozen=True)
class PartnerEntry:
    partner_id: Optional[int]
    name: Optional[str] = None
    started_on: str = ""
    ended_on: str = ""
    active_now: Optional[bool] = None


def _active_now(started: Any, ended: Any) -> Optional[bool]:
    """Whether a partnership covers today; None when it has no start date."""
    if not isinstance(started, (datetime.date, datetime.datetime)):
        return None
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    start = (
        started
        if isinstance(started, datetime.datetime)
        else datetime.datetime.combine(started, datetime.time())
    )
    if start > now:
        return False
    if isinstance(ended, (datetime.date, datetime.datetime)):
        end = (
            ended
            if isinstance(ended, datetime.datetime)
            else datetime.datetime.combine(ended, datetime.time.max)
        )
        return end >= now
    return True


@dataclass(frozen=True)
class ProjectPartnersEvidence(EvidenceBase):
    """Partnerships recorded on one project, oldest first."""

    status: DomainStatus
    project_id: int
    operation: str = PARTNERS_OPERATION
    partners_total: Optional[int] = None
    partners: Tuple[PartnerEntry, ...] = ()
    provenance: str = PARTNERS_PROVENANCE

    _CITATION_KIND = "partners"
    _CITATION_TITLE = "Project {id} partners"
    _CITATION_HEADING = "project_partners"
    _CITATION_SOURCE = {
        "path": "backend/services/project_partnership_service.py",
        "symbol": "ProjectPartnershipService.get_partnerships_by_project",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.partners:
            shown = self.partners[:_MAX_PARTNERS]
            label = "project_partners (oldest partnership first"
            if self.partners_total is not None and self.partners_total > len(shown):
                label += f", showing {len(shown)} of {self.partners_total})"
            else:
                label += f", complete list, {len(shown)} items)"
            lines.append(label + ":")
            for position, entry in enumerate(shown, start=1):
                name = quoted(entry.name, 80) if entry.name else ""
                parts = [f"#{entry.partner_id}" + (f" {name}" if name else "")]
                if entry.active_now is not None:
                    parts.append("active now" if entry.active_now else "not active now")
                if entry.started_on:
                    parts.append(f"started: {entry.started_on}")
                if entry.ended_on:
                    parts.append(f"ended: {entry.ended_on}")
                lines.append(f"{position}. " + " | ".join(parts))
        elif self.partners_total == 0:
            lines.append("project_partners: none")
        return lines


async def get_project_partners_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectPartnersEvidence:
    """Authorized read-only partnerships list for one project."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectPartnersEvidence(status=status, project_id=project_id)

    try:
        rows = await db.fetch_all(
            query=_PARTNERS_QUERY, values={"project_id": project_id}
        )
    except Exception:
        logger.exception(f"project {project_id} partnerships fetch failed")
        return ProjectPartnersEvidence(status="UNAVAILABLE", project_id=project_id)

    entries = tuple(
        PartnerEntry(
            partner_id=_attr(row, "partner_id"),
            name=_attr(row, "name"),
            started_on=_iso_day(_attr(row, "started_on")),
            ended_on=_iso_day(_attr(row, "ended_on")),
            active_now=_active_now(_attr(row, "started_on"), _attr(row, "ended_on")),
        )
        for row in rows or []
    )
    return ProjectPartnersEvidence(
        status="OK",
        project_id=project_id,
        partners_total=len(entries),
        partners=entries,
    )
