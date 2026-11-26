from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from aiocache import SimpleMemoryCache
from loguru import logger

from chat.domain._rows import _attr
from chat.domain.evidence import DomainStatus, EvidenceBase, as_of_now
from chat.env import env_float
from chat.domain.project_entries import (
    ProjectEntry,
    entry_from_dto,
    render_project_entries,
)

TRENDING_OPERATION = "get_trending_projects"
TRENDING_PROVENANCE = "StatsService.get_popular_projects"

_RESULT_LIMIT = 5


@dataclass(frozen=True)
class TrendingProjectsEvidence(EvidenceBase):
    """Projects ranked by recent mapping/validation lock activity."""

    status: DomainStatus
    user_id: int
    operation: str = TRENDING_OPERATION
    projects: Tuple[ProjectEntry, ...] = ()
    as_of: Optional[str] = None
    provenance: str = TRENDING_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "global"
    _CITATION_KIND = "trending"
    _CITATION_TITLE = "Tasking Manager trending projects"
    _CITATION_HEADING = "trending_projects"
    _CITATION_SOURCE = {
        "path": "backend/services/stats_service.py",
        "symbol": "StatsService.get_popular_projects",
    }
    _CITATION_ID_TEMPLATE = "tm:global:{kind}"
    _CITATION_DOC_TEMPLATE = "tasking_manager:global"

    def _scope_id(self) -> Any:
        return "tm"

    def _body_lines(self) -> List[str]:
        lines = [
            "ranking: most contributors (distinct users locking tasks to map or "
            "validate) over the last 90 days, published public projects, highest first"
        ]
        if not self.projects:
            lines.append("projects: none with recent activity")
            return lines
        lines.append(f"trending_projects ({len(self.projects)}, ranked):")
        lines.extend(render_project_entries(self.projects, limit=_RESULT_LIMIT))
        return lines


# The ranking scans 90 days of task_history: each worker reuses it for a while.
_CACHE_TTL_SECONDS = 600.0
_CACHE = SimpleMemoryCache(namespace="rag_trending")
_CACHE_AS_OF: dict = {}
_REFRESH = asyncio.Lock()


async def _cached_entries(db: Any) -> Tuple[ProjectEntry, ...]:
    ttl = env_float("RAG_TRENDING_CACHE_TTL", _CACHE_TTL_SECONDS)
    if ttl > 0:
        cached = await _CACHE.get("entries")
        if cached is not None:
            return cached
    async with _REFRESH:
        if ttl > 0:
            cached = await _CACHE.get("entries")
            if cached is not None:
                return cached
        from backend.services.stats_service import StatsService

        results = await StatsService.get_popular_projects(db)
        entries = tuple(
            entry_from_dto(dto)
            for dto in (_attr(results, "results") or [])[:_RESULT_LIMIT]
        )
        _CACHE_AS_OF["v"] = as_of_now()
        if ttl > 0:
            await _CACHE.set("entries", entries, ttl=ttl)
        return entries


async def reset_trending_cache() -> None:
    """Test hook."""
    await _CACHE.clear()


async def get_trending_projects_evidence(
    user_id: int, db: Any
) -> TrendingProjectsEvidence:
    """Read-only popularity ranking for the authenticated asker."""
    try:
        entries = await _cached_entries(db)
        return TrendingProjectsEvidence(
            status="OK", user_id=user_id, projects=entries, as_of=_CACHE_AS_OF.get("v")
        )
    except Exception:
        logger.exception(f"user {user_id} trending projects fetch failed")
        return TrendingProjectsEvidence(status="UNAVAILABLE", user_id=user_id)
