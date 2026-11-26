from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted, safe_value

ORG_OPERATION = "get_organisation_info"
ORG_PROVENANCE = "organisations + projects + campaign_organisations"

_MAX_CAMPAIGNS = 10
_MAX_DESCRIPTION = 240
_MAX_CANDIDATES = 5

_EXACT_QUERY = """
    SELECT id, name, slug, url, description
    FROM organisations
    WHERE lower(name) = lower(:name) OR lower(slug) = lower(:name)
    ORDER BY (lower(name) = lower(:name)) DESC
    LIMIT 1
"""

_PARTIAL_QUERY = """
    SELECT id, name, slug, url, description, COUNT(*) OVER () AS matches
    FROM organisations
    WHERE name ILIKE :pattern ESCAPE '\\' OR slug ILIKE :pattern ESCAPE '\\'
    ORDER BY length(name) ASC, name ASC
    LIMIT :limit
"""

_PROJECT_COUNTS_QUERY = """
    SELECT COUNT(*) FILTER (WHERE status = 1) AS published,
           COUNT(*) FILTER (WHERE status = 2) AS draft,
           COUNT(*) FILTER (WHERE status = 0) AS archived
    FROM projects
    WHERE organisation_id = :organisation_id
"""

_CAMPAIGNS_QUERY = """
    SELECT c.name, COUNT(*) OVER () AS total
    FROM campaigns c
    JOIN campaign_organisations co ON co.campaign_id = c.id
    WHERE co.organisation_id = :organisation_id
    ORDER BY c.name ASC
    LIMIT :limit
"""


def _like_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@dataclass(frozen=True)
class OrganisationInfoEvidence(EvidenceBase):
    """One organisation's public profile, project counts and campaigns."""

    status: DomainStatus
    organisation_name: str
    operation: str = ORG_OPERATION
    organisation_id: Optional[int] = None
    slug: Optional[str] = None
    url: Optional[str] = None
    description: Optional[str] = None
    projects_published: Optional[int] = None
    projects_draft: Optional[int] = None
    projects_archived: Optional[int] = None
    campaigns_total: Optional[int] = None
    campaigns: Tuple[str, ...] = ()
    # Several organisations matched the name loosely: ask which one.
    candidates: Tuple[str, ...] = ()
    provenance: str = ORG_PROVENANCE

    _CONTEXT_FIELD = "organisation_name"
    _CONTEXT_LABEL = "organisation"
    _CITATION_SCOPE = "organisation"
    _CITATION_KIND = "info"
    _CITATION_TITLE = "Organisation {id}"
    _CITATION_HEADING = "organisation_info"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/organisation.py",
        "symbol": "Organisation",
    }

    def _scope_id(self) -> Any:
        return (
            self.organisation_id
            if self.organisation_id is not None
            else (self.organisation_name)
        )

    def _body_lines(self) -> List[str]:
        if self.candidates:
            names = ", ".join(quoted(name, 80) for name in self.candidates)
            return [
                "several organisations match that name; ask which one is meant",
                f"matching_organisations: {names}",
            ]
        lines: List[str] = []
        if self.slug:
            lines.append(
                f"organisation_page: {_base_url()}/organisations/{safe_value(self.slug, 64)}/"
            )
        if self.url:
            lines.append(f"website: {safe_value(self.url, 120)}")
        if self.description:
            lines.append(f"description: {quoted(self.description, _MAX_DESCRIPTION)}")
        if self.projects_published is not None:
            parts = [f"{self.projects_published} published"]
            if self.projects_draft is not None:
                parts.append(f"{self.projects_draft} draft")
            if self.projects_archived is not None:
                parts.append(f"{self.projects_archived} archived")
            lines.append("organisation_projects (any visibility): " + ", ".join(parts))
        if self.campaigns:
            label = "organisation_campaigns"
            if self.campaigns_total and self.campaigns_total > len(self.campaigns):
                label += f" (showing {len(self.campaigns)} of {self.campaigns_total})"
            lines.append(
                f"{label}: " + ", ".join(quoted(name, 80) for name in self.campaigns)
            )
        return lines


def _base_url() -> str:
    from chat.domain.links import _base_url as base

    return base()


async def get_organisation_info_evidence(
    user_id: int, project_id: Any, db: Any, filters: Optional[dict] = None
) -> OrganisationInfoEvidence:
    """Read-only organisation profile for the route's ``organisation`` filter.

    Matches the exact name or slug first (case-insensitive), then a partial
    name; several partial matches come back as candidates to choose from.
    """
    name = str((filters or {}).get("organisation") or "").strip()
    if not name:
        return OrganisationInfoEvidence(status="NOT_FOUND", organisation_name="")

    try:
        org = await db.fetch_one(query=_EXACT_QUERY, values={"name": name})
        if org is None:
            rows = await db.fetch_all(
                query=_PARTIAL_QUERY,
                values={"pattern": _like_pattern(name), "limit": _MAX_CANDIDATES},
            )
            if not rows:
                return OrganisationInfoEvidence(
                    status="NOT_FOUND", organisation_name=name
                )
            if len(rows) > 1:
                return OrganisationInfoEvidence(
                    status="OK",
                    organisation_name=name,
                    candidates=tuple(str(_attr(row, "name")) for row in rows),
                )
            org = rows[0]
        org_id = _attr(org, "id")
        counts = await db.fetch_one(
            query=_PROJECT_COUNTS_QUERY, values={"organisation_id": org_id}
        )
        campaign_rows = await db.fetch_all(
            query=_CAMPAIGNS_QUERY,
            values={"organisation_id": org_id, "limit": _MAX_CAMPAIGNS},
        )
    except Exception:
        logger.exception(f"organisation {name!r} lookup failed")
        return OrganisationInfoEvidence(status="UNAVAILABLE", organisation_name=name)

    return OrganisationInfoEvidence(
        status="OK",
        organisation_name=str(_attr(org, "name") or name),
        organisation_id=org_id,
        slug=_attr(org, "slug"),
        url=_attr(org, "url"),
        description=_attr(org, "description"),
        projects_published=_attr(counts, "published"),
        projects_draft=_attr(counts, "draft"),
        projects_archived=_attr(counts, "archived"),
        campaigns_total=_attr(campaign_rows[0], "total") if campaign_rows else 0,
        campaigns=tuple(
            str(_attr(row, "name")) for row in campaign_rows or [] if _attr(row, "name")
        ),
    )
