"""One task in one project: status, who worked on it, history and comments."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.links import task_url
from chat.domain.project_activity import describe_action
from chat.domain.task_counts import status_label

TASK_OPERATION = "get_task_detail"
TASK_PROVENANCE = "tasks + task_history (one task)"

_MAX_EVENTS = 10
_MAX_COMMENT_CHARS = 300

_TASK_QUERY = """
    SELECT t.id, t.task_status,
           mapper.username AS mapped_by, validator.username AS validated_by,
           locker.username AS locked_by
    FROM tasks t
    LEFT JOIN users mapper ON mapper.id = t.mapped_by
    LEFT JOIN users validator ON validator.id = t.validated_by
    LEFT JOIN users locker ON locker.id = t.locked_by
    WHERE t.project_id = :project_id AND t.id = :task_id
"""

# Newest first, comments included (they are what "what did the validator say"
# asks about).
_HISTORY_QUERY = """
    SELECT th.action, th.action_text, th.action_date, u.username,
           COUNT(*) OVER () AS events_total
    FROM task_history th
    LEFT JOIN users u ON u.id = th.user_id
    WHERE th.project_id = :project_id AND th.task_id = :task_id
    ORDER BY th.action_date DESC, th.id DESC
    LIMIT :limit
"""


def _minute(value: Any) -> str:
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M UTC")
    return ""


@dataclass(frozen=True)
class TaskEvent:
    when: str
    who: Optional[str]
    what: str
    comment: Optional[str] = None


@dataclass(frozen=True)
class TaskDetailEvidence(EvidenceBase):
    """One task's current state and its recent history, comments included."""

    status: DomainStatus
    project_id: int
    task_id: int = 0
    operation: str = TASK_OPERATION
    task_status: Optional[str] = None
    mapped_by: Optional[str] = None
    validated_by: Optional[str] = None
    locked_by: Optional[str] = None
    events_total: Optional[int] = None
    events: Tuple[TaskEvent, ...] = ()
    provenance: str = TASK_PROVENANCE

    _CITATION_KIND = "task"
    _CITATION_TITLE = "Project {id} task"
    _CITATION_HEADING = "task_detail"
    _CITATION_SOURCE = {"path": "backend/models/postgis/task.py", "symbol": "Task"}

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        lines = [
            f"task: #{self.task_id} — {task_url(self.project_id, self.task_id)}",
            f"task_status_now: {self.task_status or 'unknown'}",
        ]
        if self.locked_by:
            lines.append(f"locked_by_now: {quoted(self.locked_by, 64)}")
        if self.mapped_by:
            lines.append(f"mapped_by: {quoted(self.mapped_by, 64)}")
        if self.validated_by:
            lines.append(f"validated_by: {quoted(self.validated_by, 64)}")
        if self.events:
            label = "task_history (newest first, comments included"
            if self.events_total and self.events_total > len(self.events):
                label += f", showing {len(self.events)} of {self.events_total})"
            else:
                label += ", complete list)"
            lines.append(label + ":")
            for position, event in enumerate(self.events, start=1):
                parts = [event.when or "unknown time"]
                if event.who:
                    parts.append(quoted(event.who, 64))
                parts.append(event.what)
                if event.comment:
                    parts.append(quoted(event.comment, _MAX_COMMENT_CHARS))
                lines.append(f"{position}. " + " | ".join(parts))
        else:
            lines.append("task_history: nothing recorded yet")
        return lines


async def get_task_detail_evidence(
    user_id: int, project_id: int, db: Any, filters: Optional[dict] = None
) -> TaskDetailEvidence:
    """Authorized read-only view of one task (``task_id`` from the route filters)."""
    task_id = _int_or_none((filters or {}).get("task_id")) or 0
    if task_id <= 0 or not project_id:
        return TaskDetailEvidence(status="NOT_FOUND", project_id=project_id or 0)

    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return TaskDetailEvidence(status=status, project_id=project_id)

    values = {"project_id": project_id, "task_id": task_id}
    try:
        task = await db.fetch_one(query=_TASK_QUERY, values=values)
        if task is None:
            return TaskDetailEvidence(status="NOT_FOUND", project_id=project_id)
        rows = await db.fetch_all(
            query=_HISTORY_QUERY, values={**values, "limit": _MAX_EVENTS}
        )
    except Exception:
        logger.exception(f"project {project_id} task {task_id} fetch failed")
        return TaskDetailEvidence(status="UNAVAILABLE", project_id=project_id)

    events = []
    for row in rows or []:
        action = str(_attr(row, "action") or "")
        is_comment = action.upper() == "COMMENT"
        events.append(
            TaskEvent(
                when=_minute(_attr(row, "action_date")),
                who=_attr(row, "username"),
                what=(
                    "commented"
                    if is_comment
                    else describe_action(action, _attr(row, "action_text"))
                ),
                comment=_attr(row, "action_text") if is_comment else None,
            )
        )
    return TaskDetailEvidence(
        status="OK",
        project_id=project_id,
        task_id=task_id,
        task_status=status_label(_attr(task, "task_status")),
        mapped_by=_attr(task, "mapped_by"),
        validated_by=_attr(task, "validated_by"),
        locked_by=_attr(task, "locked_by"),
        events_total=_int_or_none(_attr(rows[0], "events_total")) if rows else 0,
        events=tuple(events),
    )
