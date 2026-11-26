from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.auth import readable_project_ids
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted

_PUBLISHED = 1  # ProjectStatus.PUBLISHED

ACTIVE_OPERATION = "get_active_projects"
ACTIVE_PROVENANCE = "task_history + project_chat (last 24 hours)"
ACTIVE_INTERVAL_HOURS = 24
_MAX_ACTIVE = 8

MAPPING_TYPE_NAMES = {
    1: "roads",
    2: "buildings",
    3: "waterways",
    4: "land use",
    5: "other",
}

# Published, non-sandbox projects with task or discussion activity in the
# window, most recent first. Slim: no AOI geometry.
_ACTIVE_QUERY = """
    WITH recent AS (
        SELECT project_id, MAX(action_date) AS last_activity
        FROM task_history WHERE action_date >= :since GROUP BY project_id
        UNION ALL
        SELECT project_id, MAX(time_stamp) AS last_activity
        FROM project_chat WHERE time_stamp >= :since GROUP BY project_id
    ),
    latest AS (
        SELECT project_id, MAX(last_activity) AS last_activity
        FROM recent GROUP BY project_id
    )
    SELECT p.id, p.mapping_types, l.last_activity,
           COALESCE(pi_locale.name, pi_default.name) AS name
    FROM latest l
    JOIN projects p ON p.id = l.project_id
    LEFT JOIN project_info pi_locale
        ON pi_locale.project_id = p.id AND pi_locale.locale = 'en'
    LEFT JOIN project_info pi_default
        ON pi_default.project_id = p.id AND pi_default.locale = p.default_locale
    WHERE p.status = :published AND p.sandbox = false
    ORDER BY l.last_activity DESC
"""


@dataclass(frozen=True)
class ActiveProjectEntry:
    project_id: int
    name: Optional[str] = None
    mapping_types: Optional[str] = None
    last_activity: str = ""


@dataclass(frozen=True)
class ActiveProjectsEvidence(EvidenceBase):
    """Projects with task activity in the last 24 hours, most recent first."""

    status: DomainStatus
    user_id: int
    operation: str = ACTIVE_OPERATION
    active_total: Optional[int] = None
    projects: Tuple[ActiveProjectEntry, ...] = ()
    provenance: str = ACTIVE_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "global"
    _CITATION_KIND = "active_projects"
    _CITATION_TITLE = "Tasking Manager active projects"
    _CITATION_HEADING = "active_projects"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/task.py",
        "symbol": "TaskHistory",
    }
    _CITATION_ID_TEMPLATE = "tm:global:{kind}"
    _CITATION_DOC_TEMPLATE = "tasking_manager:global"

    def _scope_id(self) -> Any:
        return "tm"

    def _body_lines(self) -> List[str]:
        if not self.projects:
            return [f"active_projects (last {ACTIVE_INTERVAL_HOURS}h): none"]
        shown = self.projects[:_MAX_ACTIVE]
        label = f"active_projects (last {ACTIVE_INTERVAL_HOURS}h, most recent activity first"
        if self.active_total is not None and self.active_total > len(shown):
            label += f", showing {len(shown)} of {self.active_total})"
        else:
            label += f", complete list, {len(shown)} items)"
        lines = [label + ":"]
        for position, entry in enumerate(shown, start=1):
            line = f"{position}. #{entry.project_id}"
            if entry.name:
                line += f" {quoted(entry.name, 80)}"
            if entry.mapping_types:
                line += f" | mapping: {entry.mapping_types}"
            if entry.last_activity:
                line += f" | last activity: {entry.last_activity}"
            lines.append(line)
        return lines


def _mapping_types_text(value: Any) -> Optional[str]:
    if not value:
        return None
    names = [MAPPING_TYPE_NAMES.get(_int_or_none(item), str(item)) for item in value]
    return ", ".join(name for name in names if name)


async def get_active_projects_evidence(user_id: int, db: Any) -> ActiveProjectsEvidence:
    """Read-only active-projects list (last 24h of activity), readable only."""
    since = (
        datetime.datetime.now(datetime.timezone.utc)
        - datetime.timedelta(hours=ACTIVE_INTERVAL_HOURS)
    ).replace(tzinfo=None)
    try:
        rows = await db.fetch_all(
            query=_ACTIVE_QUERY, values={"since": since, "published": _PUBLISHED}
        )
        # Not visibility-scoped by itself: keep only projects the asker may
        # read, before counting, so a private project never shows up here.
        readable = await readable_project_ids(
            user_id, [_attr(row, "id") for row in rows or []], db
        )
    except Exception:
        logger.exception("active projects fetch failed")
        return ActiveProjectsEvidence(status="UNAVAILABLE", user_id=user_id)

    entries = [
        ActiveProjectEntry(
            project_id=int(_attr(row, "id")),
            name=_attr(row, "name"),
            mapping_types=_mapping_types_text(_attr(row, "mapping_types")),
            last_activity=_minute(_attr(row, "last_activity")),
        )
        for row in rows or []
        if _int_or_none(_attr(row, "id")) in readable
    ]
    return ActiveProjectsEvidence(
        status="OK",
        user_id=user_id,
        active_total=len(entries),
        projects=tuple(entries[:_MAX_ACTIVE]),
    )


def _minute(value: Any) -> str:
    return value.strftime("%Y-%m-%d %H:%M UTC") if hasattr(value, "strftime") else ""
