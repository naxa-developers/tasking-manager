from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Tuple, Optional

from loguru import logger

from chat.domain._rows import _attr
from chat.domain.evidence import DomainStatus, EvidenceBase
from chat.domain.project_entries import (
    ProjectEntry,
    entry_from_dto,
    render_project_entries,
)

FEATURED_OPERATION = "get_featured_projects"
FEATURED_PROVENANCE = "ProjectService.get_featured_projects"
_MAX_FEATURED = 8


@dataclass(frozen=True)
class FeaturedProjectsEvidence(EvidenceBase):
    """Site-wide featured projects."""

    status: DomainStatus
    user_id: int
    operation: str = FEATURED_OPERATION
    projects: Tuple[ProjectEntry, ...] = ()
    featured_total: Optional[int] = None
    provenance: str = FEATURED_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "global"
    _CITATION_KIND = "featured_projects"
    _CITATION_TITLE = "Tasking Manager featured projects"
    _CITATION_HEADING = "featured_projects"
    _CITATION_SOURCE = {
        "path": "backend/services/project_service.py",
        "symbol": "ProjectService.get_featured_projects",
    }
    _CITATION_ID_TEMPLATE = "tm:global:{kind}"
    _CITATION_DOC_TEMPLATE = "tasking_manager:global"

    def _scope_id(self) -> Any:
        return "tm"

    def _body_lines(self) -> List[str]:
        if not self.projects:
            return ["featured_projects: none right now"]
        label = "featured_projects (published, highest priority first"
        total = (
            self.featured_total
            if self.featured_total is not None
            else len(self.projects)
        )
        shown = min(len(self.projects), _MAX_FEATURED)
        if total > shown:
            label += f", showing {shown} of {total})"
        else:
            label += f", complete list, {shown} items)"
        lines = [label + ":"]
        lines.extend(render_project_entries(self.projects, limit=_MAX_FEATURED))
        return lines


async def get_featured_projects_evidence(
    user_id: int, db: Any
) -> FeaturedProjectsEvidence:
    """Read-only featured-projects list for the asker."""
    from backend.services.project_service import ProjectService

    try:
        dto = await ProjectService.get_featured_projects("en", db)
    except Exception:
        logger.exception("featured projects fetch failed")
        return FeaturedProjectsEvidence(status="UNAVAILABLE", user_id=user_id)

    # TM's featured list has no status filter; the bot lists published ones
    # only (a featured draft is not something users can open). Most urgent
    # first, like the Explore page.
    _PRIORITY_ORDER = {"URGENT": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    published = [
        row
        for row in (_attr(dto, "results") or [])
        if _attr(row, "status") == "PUBLISHED"
    ]
    published.sort(
        key=lambda row: (
            _PRIORITY_ORDER.get(str(_attr(row, "priority") or ""), 9),
            -(_attr(row, "project_id") or 0),
        )
    )
    entries = tuple(entry_from_dto(row) for row in published[:_MAX_FEATURED])
    return FeaturedProjectsEvidence(
        status="OK", user_id=user_id, projects=entries, featured_total=len(published)
    )
