from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from aiocache import SimpleMemoryCache
from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.evidence import DomainStatus, EvidenceBase, as_of_now, safe_value
from chat.env import env_float

GLOBAL_STATS_OPERATION = "get_global_stats"
GLOBAL_STATS_PROVENANCE = "StatsService.get_rag_global_stats"

_MAX_ORGS = 8
_MAX_CAMPAIGNS = 8

# The site-wide counts scan the tasks table, so each worker reuses them for a
# while, like the homepage stats (10 minutes). Answers may lag by up to the
# TTL. RAG_GLOBAL_STATS_CACHE_TTL=0 disables the cache.
_GLOBAL_STATS_CACHE_TTL_DEFAULT = 600.0
_GLOBAL_STATS_CACHE = SimpleMemoryCache(namespace="rag_global_stats")
_GLOBAL_STATS_KEY = "global_stats"
# One refresh at a time: concurrent misses wait and read the fresh value.
_GLOBAL_STATS_REFRESH = asyncio.Lock()


def _global_stats_cache_ttl() -> float:
    """Seconds to reuse the site-wide counts (``RAG_GLOBAL_STATS_CACHE_TTL``)."""
    value = env_float("RAG_GLOBAL_STATS_CACHE_TTL", _GLOBAL_STATS_CACHE_TTL_DEFAULT)
    return value if value >= 0 else _GLOBAL_STATS_CACHE_TTL_DEFAULT


async def _cached_global_stats(db: Any) -> Any:
    """(stats, as_of) from ``StatsService.get_rag_global_stats``, cached per worker."""
    from backend.services.stats_service import StatsService

    ttl = _global_stats_cache_ttl()
    if ttl <= 0:
        return await StatsService.get_rag_global_stats(db), as_of_now()
    cached = await _GLOBAL_STATS_CACHE.get(_GLOBAL_STATS_KEY)
    if cached is not None:
        return cached
    async with _GLOBAL_STATS_REFRESH:
        cached = await _GLOBAL_STATS_CACHE.get(_GLOBAL_STATS_KEY)
        if cached is not None:
            return cached
        # A failure raises before the set, so an error is never cached.
        stats = (await StatsService.get_rag_global_stats(db), as_of_now())
        await _GLOBAL_STATS_CACHE.set(_GLOBAL_STATS_KEY, stats, ttl=ttl)
        return stats


# "Most active projects" rankings: published, public projects only, so a
# private project is never counted (TM's homepage ranking counts every project
# an organisation ever created, drafts and archived included).
_PUBLISHED = 1  # ProjectStatus.PUBLISHED
_RANKINGS_KEY = "published_rankings"
_BY_COUNTRY_QUERY = """
    SELECT c AS name, COUNT(*) AS n
    FROM projects p CROSS JOIN LATERAL unnest(p.country) AS c
    WHERE p.status = :published AND p.private = false AND c <> ''
    GROUP BY c
    ORDER BY n DESC, c
    LIMIT :limit
"""
_BY_ORGANISATION_QUERY = """
    SELECT o.name AS name, COUNT(*) AS n
    FROM projects p JOIN organisations o ON o.id = p.organisation_id
    WHERE p.status = :published AND p.private = false
    GROUP BY o.name
    ORDER BY n DESC, o.name
    LIMIT :limit
"""


async def _cached_published_rankings(db: Any) -> Tuple[Any, Any]:
    """(by country, by organisation) counts of published public projects."""
    ttl = _global_stats_cache_ttl()
    if ttl > 0:
        cached = await _GLOBAL_STATS_CACHE.get(_RANKINGS_KEY)
        if cached is not None:
            return cached
    values = {"published": _PUBLISHED, "limit": _MAX_ORGS}
    rankings = (
        _name_counts(
            await db.fetch_all(query=_BY_COUNTRY_QUERY, values=values), "name", "n"
        ),
        _name_counts(
            await db.fetch_all(query=_BY_ORGANISATION_QUERY, values=values),
            "name",
            "n",
        ),
    )
    if ttl > 0:
        await _GLOBAL_STATS_CACHE.set(_RANKINGS_KEY, rankings, ttl=ttl)
    return rankings


async def reset_global_stats_cache() -> None:
    """Test hook: drop the cached site-wide counts."""
    await _GLOBAL_STATS_CACHE.clear()


@dataclass(frozen=True)
class GlobalStatsEvidence(EvidenceBase):
    """Site-wide aggregate counts (read-only, cache-backed)."""

    status: DomainStatus
    user_id: int
    operation: str = GLOBAL_STATS_OPERATION
    total_projects: Optional[int] = None
    total_users: Optional[int] = None
    mappers_online: Optional[int] = None
    total_validators: Optional[int] = None
    tasks_mapped: Optional[int] = None
    tasks_validated: Optional[int] = None
    total_organisations: Optional[int] = None
    total_campaigns: Optional[int] = None
    top_organisations: Tuple[Tuple[str, int], ...] = ()
    top_campaigns: Tuple[Tuple[str, int], ...] = ()
    # None = could not be loaded; () = nothing published.
    published_by_country: Optional[Tuple[Tuple[str, int], ...]] = None
    published_by_organisation: Optional[Tuple[Tuple[str, int], ...]] = None
    as_of: Optional[str] = None
    provenance: str = GLOBAL_STATS_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "global"
    _CITATION_KIND = "stats"
    _CITATION_TITLE = "Tasking Manager global statistics"
    _CITATION_HEADING = "global_stats"
    _CITATION_SOURCE = {
        "path": "backend/services/stats_service.py",
        "symbol": "StatsService.get_rag_global_stats",
    }
    _CITATION_ID_TEMPLATE = "tm:global:{kind}"
    _CITATION_DOC_TEMPLATE = "tasking_manager:global"

    def _scope_id(self) -> Any:
        return "tm"

    def _body_lines(self) -> List[str]:
        lines = [
            "scope: the whole Tasking Manager (projects of any status and visibility, all users)",
            f"users_registered: {self.total_users}",
            f"projects_total: {self.total_projects}",
            f"tasks_mapped_total: {self.tasks_mapped} (mapped or validated)",
            f"tasks_validated_total: {self.tasks_validated}",
        ]
        if self.total_validators is not None:
            lines.append(
                "users_who_validated_the_currently_validated_tasks: "
                f"{self.total_validators}"
            )
        if self.mappers_online is not None:
            lines.append(f"mappers_with_locked_tasks_now: {self.mappers_online}")
        if self.total_organisations is not None:
            lines.append(f"organisations_total: {self.total_organisations}")
        if self.total_campaigns is not None:
            lines.append(f"campaigns_total: {self.total_campaigns}")
        if self.top_organisations:
            orgs = "; ".join(
                f"{safe_value(name, 60)}: {count}"
                for name, count in self.top_organisations[:_MAX_ORGS]
            )
            lines.append(
                "organisations_by_projects_created (all time, any status,"
                f" highest first): {orgs}"
            )
        if self.top_campaigns:
            campaigns = "; ".join(
                f"{safe_value(name, 60)}: {count}"
                for name, count in self.top_campaigns[:_MAX_CAMPAIGNS]
            )
            lines.append(f"campaigns_by_project_count (highest first): {campaigns}")
        for label, ranking in (
            ("countries", self.published_by_country),
            ("organisations", self.published_by_organisation),
        ):
            field = (
                f"{label}_with_most_published_projects (public projects, highest first)"
            )
            if ranking is None:
                lines.append(f"{field}: could not be loaded right now")
            elif not ranking:
                lines.append(f"{field}: none")
            else:
                ranked = "; ".join(
                    f"{safe_value(name, 60)}: {count}" for name, count in ranking
                )
                lines.append(f"{field}: {ranked}")
        return lines


def _name_counts(
    rows: Any, name_field: str, value_field: str
) -> Tuple[Tuple[str, int], ...]:
    pairs: List[Tuple[str, int]] = []
    for row in rows or []:
        name = (
            _attr(row, name_field)
            or _attr(row, "organisation")
            or _attr(row, "campaign")
        )
        count = _int_or_none(_attr(row, value_field))
        if name and count is not None:
            pairs.append((str(name), count))
    return tuple(pairs)


async def get_global_stats_evidence(user_id: int, db: Any) -> GlobalStatsEvidence:
    """Read-only site-wide counts for the authenticated asker."""
    try:
        stats, as_of = await _cached_global_stats(db)

        top_orgs = _name_counts(
            _attr(stats, "organisations"), "organisation", "projects_created"
        )
        top_campaigns = _name_counts(
            _attr(stats, "campaigns"), "campaign", "projects_created"
        )
        try:
            by_country, by_organisation = await _cached_published_rankings(db)
        except Exception:
            logger.exception("published project rankings failed")
            by_country = by_organisation = None

        return GlobalStatsEvidence(
            status="OK",
            user_id=user_id,
            total_projects=_int_or_none(_attr(stats, "total_projects")),
            total_users=_int_or_none(_attr(stats, "total_users")),
            mappers_online=_int_or_none(_attr(stats, "mappers_online")),
            total_validators=_int_or_none(_attr(stats, "total_validators")),
            tasks_mapped=_int_or_none(_attr(stats, "tasks_mapped")),
            tasks_validated=_int_or_none(_attr(stats, "tasks_validated")),
            total_organisations=_int_or_none(_attr(stats, "total_organisations")),
            total_campaigns=_int_or_none(_attr(stats, "total_campaigns")),
            top_organisations=top_orgs,
            top_campaigns=top_campaigns,
            published_by_country=by_country,
            published_by_organisation=by_organisation,
            as_of=as_of,
        )
    except Exception:
        logger.exception(f"user {user_id} global stats fetch failed")
        return GlobalStatsEvidence(status="UNAVAILABLE", user_id=user_id)
