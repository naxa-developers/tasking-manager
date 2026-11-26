from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from aiocache import SimpleMemoryCache
from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _names
from chat.domain.auth import authorize_project
from chat.domain.evidence import (
    DomainStatus,
    EvidenceBase,
    as_of_now,
    quoted,
    safe_value,
)
from chat.domain.links import project_chat_url
from chat.domain.task_counts import TaskCounts, fetch_task_counts

OPERATION = "get_project_stats"
PROVENANCE = "tasks (live count by current status)"

SUMMARY_OPERATION = "get_project_summary"
SUMMARY_PROVENANCE = "ProjectService.get_project_summary"

# Short-TTL aggregate cache; auth is checked before the cache on every request.
# Answers may lag live counts by up to the TTL. RAG_STATS_CACHE_TTL=0 disables.
_STATS_CACHE_TTL_DEFAULT = 30.0
_STATS_CACHE = SimpleMemoryCache(namespace="rag_stats")


def _stats_cache_ttl() -> float:
    """Seconds to reuse live task aggregates (``RAG_STATS_CACHE_TTL``; 0 disables)."""
    raw = os.environ.get("RAG_STATS_CACHE_TTL", "")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return _STATS_CACHE_TTL_DEFAULT
    return value if value >= 0 else _STATS_CACHE_TTL_DEFAULT


async def cached_task_counts(project_id: int, db: Any) -> Tuple[TaskCounts, str]:
    """Live status breakdown with a short per-project TTL, and when it was read.

    Counted from ``tasks`` directly: the counters stored on ``projects`` count
    only tasks currently in MAPPED as "mapped", and can drift.
    """
    ttl = _stats_cache_ttl()
    if ttl <= 0:
        return await fetch_task_counts(project_id, db), as_of_now()
    key = f"task_counts:{project_id}"
    cached = await _STATS_CACHE.get(key)
    if cached is not None:
        return cached
    value = (await fetch_task_counts(project_id, db), as_of_now())
    await _STATS_CACHE.set(key, value, ttl=ttl)
    return value


async def reset_stats_cache() -> None:
    """Test hook: drop all cached aggregates."""
    await _STATS_CACHE.clear()


def _int_field(obj: Any, name: str) -> Optional[int]:
    return _int_or_none(_attr(obj, name))


@dataclass(frozen=True)
class DomainEvidence(EvidenceBase):
    status: DomainStatus
    project_id: int
    operation: str = OPERATION
    counts: Optional[TaskCounts] = None
    as_of: Optional[str] = None
    provenance: str = PROVENANCE

    _CITATION_KIND = "stats"
    _CITATION_TITLE = "Project {id} live stats"
    _CITATION_HEADING = "project_stats"
    _CITATION_SOURCE = {
        "path": "chat/domain/task_counts.py",
        "symbol": "TaskCounts",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        if self.counts is None:
            return []
        return self.counts.lines()


@dataclass(frozen=True)
class ProjectSummaryEvidence(EvidenceBase):
    """Small allowlisted slice of ProjectSummary for the LLM."""

    status: DomainStatus
    project_id: int
    operation: str = SUMMARY_OPERATION
    name: Optional[str] = None
    project_status: Optional[str] = None
    private: Optional[bool] = None
    priority: Optional[str] = None
    difficulty: Optional[str] = None
    organisation_name: Optional[str] = None
    # Username of the project's creator, as the project page shows it.
    author: Optional[str] = None
    percent_mapped: Optional[int] = None
    percent_validated: Optional[int] = None
    # Live counts, so a "how many are left?" question routed here still gets
    # the exact numbers (the stored percentages above can drift).
    counts: Optional[TaskCounts] = None
    short_description: Optional[str] = None
    due_date: Optional[str] = None
    created: Optional[str] = None
    last_updated: Optional[str] = None
    mapping_types: Tuple[str, ...] = ()
    campaigns: Tuple[str, ...] = ()
    country: Tuple[str, ...] = ()
    mapping_editors: Tuple[str, ...] = ()
    validation_editors: Tuple[str, ...] = ()
    provenance: str = SUMMARY_PROVENANCE

    _CITATION_KIND = "summary"
    _CITATION_TITLE = "Project {id} live summary"
    _CITATION_HEADING = "project_summary"
    _CITATION_SOURCE = {
        "path": "backend/services/project_service.py",
        "symbol": "ProjectService.get_project_summary",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.name:
            lines.append(f"name: {quoted(self.name, 160)}")
        if self.project_status:
            lines.append(f"status: {safe_value(self.project_status, 64)}")
        if self.private is not None:
            lines.append(f"private: {self.private}")
        if self.priority:
            lines.append(f"priority: {safe_value(self.priority, 64)}")
        if self.difficulty:
            lines.append(f"difficulty: {safe_value(self.difficulty, 64)}")
        if self.organisation_name:
            lines.append(f"organisation: {quoted(self.organisation_name, 120)}")
        if self.author:
            lines.append(f"created_by: {quoted(self.author, 64)}")
        # TM notifies @mentioned users, contributors and followers of a project
        # chat post (MessageService.send_message_after_chat), not the creator
        # by default: hence the @mention advice.
        lines.append(
            "contact: post in the project's Questions and Comments section"
            + (f" and @mention {safe_value(self.author, 64)}" if self.author else "")
            + f" — {project_chat_url(self.project_id)}"
        )
        if self.counts is not None:
            lines.append(f"tasks_in_short: {self.counts.in_short()}")
        else:
            if self.percent_mapped is not None:
                lines.append(
                    f"percent_mapped: {self.percent_mapped}%"
                    " (mapped + validated, bad imagery excluded)"
                )
            if self.percent_validated is not None:
                lines.append(f"percent_validated: {self.percent_validated}%")
        if self.mapping_types:
            types = ", ".join(safe_value(t, 32).lower() for t in self.mapping_types[:8])
            lines.append(f"what_to_map: {types}")
        if self.created:
            lines.append(f"created: {self.created}")
        if self.last_updated:
            lines.append(f"last_updated: {self.last_updated}")
        if self.due_date:
            lines.append(f"due_date: {self.due_date}")
        if self.country:
            countries = ", ".join(safe_value(c, 64) for c in self.country[:10])
            lines.append(f"country: {countries}")
        if self.campaigns:
            campaigns = ", ".join(quoted(c, 80) for c in self.campaigns[:10])
            lines.append(f"campaigns: {campaigns}")
        if self.mapping_editors:
            editors = ", ".join(safe_value(e, 32) for e in self.mapping_editors[:10])
            lines.append(f"mapping_editors: {editors}")
        if self.validation_editors:
            editors = ", ".join(safe_value(e, 32) for e in self.validation_editors[:10])
            lines.append(f"validation_editors: {editors}")
        if self.short_description:
            lines.append(f"summary: {quoted(self.short_description, 400)}")
        return lines


async def get_project_stats_evidence(
    user_id: int, project_id: int, db: Any
) -> DomainEvidence:
    """Authorized read-only fetch of live task aggregates."""
    from backend.exceptions import NotFound

    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return DomainEvidence(status=status, project_id=project_id)

    try:
        counts, as_of = await cached_task_counts(project_id, db)
    except NotFound:
        return DomainEvidence(status="NOT_FOUND", project_id=project_id)
    except Exception:
        logger.exception(f"project {project_id} stats fetch failed")
        return DomainEvidence(status="UNAVAILABLE", project_id=project_id)

    return DomainEvidence(
        status="OK", project_id=project_id, counts=counts, as_of=as_of
    )


async def get_project_summary_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectSummaryEvidence:
    """Authorized read-only fetch of live project attributes."""
    from backend.exceptions import NotFound

    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectSummaryEvidence(status=status, project_id=project_id)

    try:
        from backend.services.project_service import ProjectService

        summary = await ProjectService.get_project_summary(project_id, db)
    except NotFound:
        return ProjectSummaryEvidence(status="NOT_FOUND", project_id=project_id)
    except Exception:
        logger.exception(f"project {project_id} summary fetch failed")
        return ProjectSummaryEvidence(status="UNAVAILABLE", project_id=project_id)

    info = _attr(summary, "project_info")
    name = None
    short_description = None
    if info is not None:
        short_description = (
            getattr(info, "short_description", None)
            if not isinstance(info, dict)
            else info.get("short_description")
        )
        name = (
            getattr(info, "name", None)
            if not isinstance(info, dict)
            else info.get("name")
        )

    private = _attr(summary, "private")
    due_date = _attr(summary, "due_date")
    try:
        counts: Optional[TaskCounts] = (await cached_task_counts(project_id, db))[0]
    except Exception:
        logger.exception(f"project {project_id} task counts fetch failed")
        counts = None

    def _day(value: Any) -> Optional[str]:
        return value.strftime("%Y-%m-%d") if hasattr(value, "strftime") else None

    return ProjectSummaryEvidence(
        status="OK",
        project_id=project_id,
        name=str(name) if name else None,
        project_status=_attr(summary, "status"),
        private=bool(private) if private is not None else None,
        priority=_attr(summary, "priority"),
        difficulty=_attr(summary, "difficulty"),
        organisation_name=_attr(summary, "organisation_name"),
        author=_attr(summary, "author"),
        percent_mapped=_int_field(summary, "percent_mapped"),
        percent_validated=_int_field(summary, "percent_validated"),
        counts=counts,
        short_description=(str(short_description) if short_description else None),
        due_date=_day(due_date),
        created=_day(_attr(summary, "created")),
        last_updated=_day(_attr(summary, "last_updated")),
        mapping_types=_str_tuple(_attr(summary, "mapping_types")),
        campaigns=_names(_attr(summary, "campaigns")),
        country=_str_tuple(_attr(summary, "country_tag")),
        mapping_editors=_str_tuple(_attr(summary, "mapping_editors")),
        validation_editors=_str_tuple(_attr(summary, "validation_editors")),
    )


def _str_tuple(value: Any) -> Tuple[str, ...]:
    """Normalize a list-ish DTO field to a tuple of strings."""
    if not value:
        return ()
    if isinstance(value, str):
        return (value,)
    return tuple(str(item) for item in value if item is not None)
