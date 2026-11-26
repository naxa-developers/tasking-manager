from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _int_or_zero, _iso_day
from chat.domain.auth import readable_project_ids
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.links import task_url
from chat.domain.task_counts import STATUS_LABELS, status_label

USER_TASKS_OPERATION = "get_user_submitted_tasks"
USER_TASKS_PROVENANCE = "tasks.mapped_by + task_history + task_invalidation_history"

_MAX_TASKS = 5
_MAX_INVALIDATIONS = 3

# Projects the asker has mapped in, or has an open invalidation in (an
# invalidation clears tasks.mapped_by, so both sources are needed).
_PROJECTS_QUERY = """
    SELECT DISTINCT project_id FROM tasks WHERE mapped_by = :user_id
    UNION
    SELECT DISTINCT project_id FROM task_invalidation_history
    WHERE mapper_id = :user_id AND is_closed = false
"""

# Current status of every task still credited to the asker as its mapper.
_STATUS_QUERY = """
    SELECT task_status, COUNT(*) AS n
    FROM tasks
    WHERE mapped_by = :user_id AND project_id = ANY(:project_ids)
    GROUP BY task_status
"""

# The asker's most recent submissions (mapped state changes), newest first,
# with each task's status now.
_RECENT_QUERY = """
    SELECT s.project_id, s.task_id, s.submitted, t.task_status
    FROM (
        SELECT DISTINCT ON (th.project_id, th.task_id)
               th.project_id, th.task_id, th.action_date AS submitted
        FROM task_history th
        WHERE th.user_id = :user_id
          AND th.action = 'STATE_CHANGE'
          AND th.action_text = 'MAPPED'
          AND th.project_id = ANY(:project_ids)
        ORDER BY th.project_id, th.task_id, th.action_date DESC
    ) s
    JOIN tasks t ON t.id = s.task_id AND t.project_id = s.project_id
    ORDER BY s.submitted DESC
    LIMIT :limit
"""

# Invalidations of the asker's work that are still open (not yet re-mapped and
# validated), with the invalidator's comment made at that time.
_OPEN_INVALIDATIONS_QUERY = """
    SELECT tih.project_id, tih.task_id, tih.invalidated_date,
           u.username AS invalidator_username,
           (
               SELECT th.action_text
               FROM task_history th
               WHERE th.project_id = tih.project_id
                 AND th.task_id = tih.task_id
                 AND th.action = 'COMMENT'
                 AND th.user_id = tih.invalidator_id
                 AND th.action_date <= tih.invalidated_date + INTERVAL '10 minutes'
               ORDER BY th.action_date DESC
               LIMIT 1
           ) AS validator_comment,
           COUNT(*) OVER () AS open_total
    FROM task_invalidation_history tih
    LEFT JOIN users u ON u.id = tih.invalidator_id
    WHERE tih.mapper_id = :user_id
      AND tih.is_closed = false
      AND tih.project_id = ANY(:project_ids)
    ORDER BY tih.invalidated_date DESC NULLS LAST
    LIMIT :limit
"""


@dataclass(frozen=True)
class SubmittedTask:
    task_id: Optional[int]
    project_id: Optional[int]
    status: Optional[str] = None
    submitted: str = ""


@dataclass(frozen=True)
class InvalidationEntry:
    project_id: Optional[int]
    task_id: Optional[int]
    invalidated: str = ""
    invalidator: Optional[str] = None
    validator_comment: Optional[str] = None


@dataclass(frozen=True)
class UserTasksEvidence(EvidenceBase):
    """What happened to the tasks the asker mapped (submitted)."""

    status: DomainStatus
    user_id: int
    operation: str = USER_TASKS_OPERATION
    status_counts: Tuple[Tuple[str, int], ...] = ()
    recent: Tuple[SubmittedTask, ...] = ()
    open_invalidations_total: Optional[int] = None
    invalidations: Tuple[InvalidationEntry, ...] = ()
    provenance: str = USER_TASKS_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "tasks"
    _CITATION_TITLE = "User submitted tasks"
    _CITATION_HEADING = "user_tasks"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/task.py",
        "symbol": "Task, TaskHistory, TaskInvalidationHistory",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def project_ids(self) -> Tuple[int, ...]:
        ids = [t.project_id for t in self.recent] + [
            i.project_id for i in self.invalidations
        ]
        return tuple(pid for pid in ids if pid is not None)

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.status_counts:
            summary = ", ".join(
                f"{count} {label}" for label, count in self.status_counts
            )
            lines.append(f"tasks_you_mapped_by_current_status: {summary}")
        else:
            lines.append(
                "tasks_you_mapped_by_current_status: none currently credited to you"
            )
        if self.recent:
            lines.append(f"your_latest_submissions (newest first, {len(self.recent)}):")
            for position, entry in enumerate(self.recent, start=1):
                parts = [f"task #{entry.task_id} in project #{entry.project_id}"]
                if entry.status:
                    parts.append(f"now: {entry.status}")
                if entry.submitted:
                    parts.append(f"submitted: {entry.submitted}")
                if entry.project_id is not None and entry.task_id is not None:
                    parts.append(task_url(entry.project_id, entry.task_id))
                lines.append(f"{position}. " + " | ".join(parts))
        if self.open_invalidations_total is not None:
            lines.append(
                "your_tasks_invalidated_and_not_yet_fixed: "
                f"{self.open_invalidations_total}"
            )
        for position, entry in enumerate(self.invalidations, start=1):
            parts = [f"task #{entry.task_id} in project #{entry.project_id}"]
            if entry.invalidated:
                parts.append(f"invalidated: {entry.invalidated}")
            if entry.invalidator:
                parts.append(f"by: {quoted(entry.invalidator, 60)}")
            if entry.validator_comment:
                parts.append(
                    f"validator comment: {quoted(entry.validator_comment, 200)}"
                )
            else:
                parts.append("validator comment: none recorded")
            lines.append(f"{position}. " + " | ".join(parts))
        return lines


async def get_user_tasks_evidence(user_id: int, db: Any) -> UserTasksEvidence:
    """Read-only status of the asker's submitted tasks, readable projects only."""
    try:
        project_rows = await db.fetch_all(
            query=_PROJECTS_QUERY, values={"user_id": user_id}
        )
        candidates = [_attr(row, "project_id") for row in project_rows or []]
        readable = sorted(await readable_project_ids(user_id, candidates, db))
        if not readable:
            return UserTasksEvidence(status="OK", user_id=user_id)
        values = {"user_id": user_id, "project_ids": readable}

        status_rows = await db.fetch_all(query=_STATUS_QUERY, values=values)
        recent_rows = await db.fetch_all(
            query=_RECENT_QUERY, values={**values, "limit": _MAX_TASKS}
        )
        invalidation_rows = await db.fetch_all(
            query=_OPEN_INVALIDATIONS_QUERY,
            values={**values, "limit": _MAX_INVALIDATIONS},
        )
    except Exception:
        logger.exception(f"user {user_id} submitted-task fetch failed")
        return UserTasksEvidence(status="UNAVAILABLE", user_id=user_id)

    by_status: Dict[int, int] = {}
    for row in status_rows or []:
        status = _int_or_none(_attr(row, "task_status"))
        if status is not None:
            by_status[status] = _int_or_zero(_attr(row, "n"))
    status_counts = tuple(
        (STATUS_LABELS[status], by_status[status])
        for status in sorted(by_status)
        if status in STATUS_LABELS and by_status[status]
    )
    recent = tuple(
        SubmittedTask(
            task_id=_int_or_none(_attr(row, "task_id")),
            project_id=_int_or_none(_attr(row, "project_id")),
            status=status_label(_attr(row, "task_status")),
            submitted=_iso_day(_attr(row, "submitted")),
        )
        for row in recent_rows or []
    )
    invalidations = tuple(
        InvalidationEntry(
            project_id=_int_or_none(_attr(row, "project_id")),
            task_id=_int_or_none(_attr(row, "task_id")),
            invalidated=_iso_day(_attr(row, "invalidated_date")),
            invalidator=_attr(row, "invalidator_username"),
            validator_comment=_attr(row, "validator_comment"),
        )
        for row in invalidation_rows or []
    )
    open_total = (
        _int_or_zero(_attr(invalidation_rows[0], "open_total"))
        if invalidation_rows
        else 0
    )
    return UserTasksEvidence(
        status="OK",
        user_id=user_id,
        status_counts=status_counts,
        recent=recent,
        open_invalidations_total=open_total,
        invalidations=invalidations,
    )
