from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted, safe_value
from chat.domain.task_counts import STATUS_LABELS, fetch_task_counts

ACTIVITY_OPERATION = "get_project_activity"
ACTIVITY_PROVENANCE = "StatsService.get_latest_activity + tasks by status"

# stats_service.get_latest_activity pages at 10 events; page 1 is the newest.
_MAX_EVENTS = 10

# task_history.action values, as a TM user would say them. For lock actions
# action_text holds how long the lock was held.
_ACTION_LABELS = {
    "LOCKED_FOR_MAPPING": "locked for mapping",
    "LOCKED_FOR_VALIDATION": "locked for validation",
    "AUTO_UNLOCKED_FOR_MAPPING": "mapping lock expired",
    "AUTO_UNLOCKED_FOR_VALIDATION": "validation lock expired",
    "EXTENDED_FOR_MAPPING": "mapping lock extended",
    "EXTENDED_FOR_VALIDATION": "validation lock extended",
}
_STATE_LABELS = {
    "MAPPED": "marked mapped",
    "VALIDATED": "marked validated",
    "INVALIDATED": "invalidated (sent back for more mapping)",
    "BADIMAGERY": "marked bad imagery",
    "READY": "reset to ready",
}
_LOCK_ACTIONS = frozenset(
    {
        "LOCKED_FOR_MAPPING",
        "LOCKED_FOR_VALIDATION",
        "EXTENDED_FOR_MAPPING",
        "EXTENDED_FOR_VALIDATION",
        "AUTO_UNLOCKED_FOR_MAPPING",
        "AUTO_UNLOCKED_FOR_VALIDATION",
    }
)


def _minute(value: Any) -> str:
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M UTC")
    if isinstance(value, datetime.date):
        return value.strftime("%Y-%m-%d")
    return ""


def describe_action(action: Optional[str], text: Optional[str]) -> str:
    """One task_history event in TM's own words."""
    action = (action or "").upper()
    text = (text or "").strip()
    if action == "STATE_CHANGE":
        return _STATE_LABELS.get(text.upper(), f"status changed to {text.lower()}")
    label = _ACTION_LABELS.get(action, action.lower().replace("_", " "))
    if action in _LOCK_ACTIONS and text:
        return f"{label} (held for {safe_value(text, 16)})"
    return label


@dataclass(frozen=True)
class ActivityEvent:
    task_id: Optional[int]
    action: Optional[str] = None
    action_date: str = ""
    action_by: Optional[str] = None


@dataclass(frozen=True)
class ProjectActivityEvidence(EvidenceBase):
    """Latest task activity in a project, plus the current task status mix."""

    status: DomainStatus
    project_id: int
    operation: str = ACTIVITY_OPERATION
    events_total: Optional[int] = None
    events: Tuple[ActivityEvent, ...] = ()
    tasks_by_status: Tuple[Tuple[str, int], ...] = ()
    provenance: str = ACTIVITY_PROVENANCE

    _CITATION_KIND = "activity"
    _CITATION_TITLE = "Project {id} latest activity"
    _CITATION_HEADING = "project_activity"
    _CITATION_SOURCE = {
        "path": "backend/services/stats_service.py",
        "symbol": "StatsService.get_latest_activity",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    @staticmethod
    def _event_line(event: ActivityEvent) -> str:
        parts = [f"task #{event.task_id}"]
        if event.action:
            parts.append(event.action)
        if event.action_date:
            parts.append(event.action_date)
        if event.action_by:
            parts.append(f"by {quoted(event.action_by, 64)}")
        return " | ".join(parts)

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.events:
            shown = self.events[:_MAX_EVENTS]
            label = "recent_task_events (newest first, comments excluded"
            if self.events_total is not None and self.events_total > len(shown):
                label += f", showing {len(shown)} of {self.events_total})"
            else:
                label += f", complete list, {len(shown)} items)"
            lines.append(label + ":")
            lines.extend(
                f"{position}. {self._event_line(event)}"
                for position, event in enumerate(shown, start=1)
            )
        elif self.events_total == 0:
            lines.append("recent_task_events: none yet")
        if self.tasks_by_status:
            breakdown = ", ".join(
                f"{count} {label}" for label, count in self.tasks_by_status
            )
            lines.append(f"tasks_by_current_status: {breakdown}")
        return lines


async def get_project_activity_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectActivityEvidence:
    """Authorized read-only latest-activity summary for one project."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectActivityEvidence(status=status, project_id=project_id)

    from backend.services.stats_service import StatsService

    events: List[ActivityEvent] = []
    events_total: Optional[int] = None
    try:
        dto = await StatsService.get_latest_activity(project_id, 1, db)
        events = [
            ActivityEvent(
                task_id=_attr(item, "task_id"),
                action=describe_action(
                    _attr(item, "action"), _attr(item, "action_text")
                ),
                action_date=_minute(_attr(item, "action_date")),
                action_by=_attr(item, "action_by"),
            )
            for item in _attr(dto, "activity") or []
        ]
        pagination = _attr(dto, "pagination")
        if pagination is not None:
            events_total = _attr(pagination, "total")
    except Exception:
        logger.exception(f"project {project_id} activity fetch failed")
        return ProjectActivityEvidence(status="UNAVAILABLE", project_id=project_id)

    # One GROUP BY over tasks, instead of a DTO per task to count statuses.
    statuses: Tuple[Tuple[str, int], ...] = ()
    try:
        counts = await fetch_task_counts(project_id, db)
        statuses = tuple(
            (STATUS_LABELS[code], counts.by_status[code])
            for code in sorted(counts.by_status)
            if code in STATUS_LABELS and counts.by_status[code]
        )
    except Exception:
        logger.exception(f"project {project_id} task-status rollup failed")

    return ProjectActivityEvidence(
        status="OK",
        project_id=project_id,
        events_total=events_total,
        events=tuple(events),
        tasks_by_status=statuses,
    )
