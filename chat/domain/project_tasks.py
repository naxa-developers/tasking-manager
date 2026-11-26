from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _int_or_zero
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.stats import cached_task_counts
from chat.domain.task_counts import (
    INVALIDATED,
    LOCKED_FOR_VALIDATION,
    MAPPED,
    VALIDATED,
    TaskCounts,
)

TASKS_OPERATION = "get_project_tasks"
TASKS_PROVENANCE = "tasks + task_history (live, per task)"

_MAX_MAPPERS = 15
_SAMPLE_TASKS_PER_MAPPER = 5
_MAX_TASK_IDS = 20

# Who submitted which tasks in this project, and where those tasks stand now.
# A mapper keeps credit for a submission even after it was invalidated: the
# history row stays, unlike tasks.mapped_by which an invalidation clears.
_MAPPERS_QUERY = (
    """
    WITH submissions AS (
        SELECT DISTINCT th.user_id, th.task_id
        FROM task_history th
        WHERE th.project_id = :project_id
          AND th.action = 'STATE_CHANGE'
          AND th.action_text = 'MAPPED'
    )
    SELECT u.username,
           COUNT(*) AS tasks_submitted,
           COUNT(*) FILTER (WHERE t.task_status = :validated) AS now_validated,
           COUNT(*) FILTER (WHERE t.task_status IN (:mapped, :locked_for_validation))
               AS now_awaiting_validation,
           COUNT(*) FILTER (WHERE t.task_status = :invalidated) AS now_needs_more_mapping,
           (array_agg(s.task_id ORDER BY s.task_id))[1:%d] AS sample_tasks,
           COUNT(*) OVER () AS mappers_total
    FROM submissions s
    JOIN tasks t ON t.id = s.task_id AND t.project_id = :project_id
    JOIN users u ON u.id = s.user_id
    GROUP BY u.username
    ORDER BY tasks_submitted DESC, u.username ASC
    LIMIT :limit
"""
    % _SAMPLE_TASKS_PER_MAPPER
)

# Tasks in one current status, with how often each was ever invalidated.
_TASKS_IN_STATUS_QUERY = """
    SELECT t.id AS task_id,
           (
               SELECT COUNT(*) FROM task_history th
               WHERE th.project_id = t.project_id AND th.task_id = t.id
                 AND th.action = 'STATE_CHANGE' AND th.action_text = 'INVALIDATED'
           ) AS times_invalidated,
           COUNT(*) OVER () AS in_status_total
    FROM tasks t
    WHERE t.project_id = :project_id AND t.task_status = ANY(:statuses)
    ORDER BY t.id ASC
    LIMIT :limit
"""

_EVER_INVALIDATED_QUERY = """
    SELECT COUNT(DISTINCT th.task_id) AS n
    FROM task_history th
    WHERE th.project_id = :project_id
      AND th.action = 'STATE_CHANGE'
      AND th.action_text = 'INVALIDATED'
"""


@dataclass(frozen=True)
class MapperTasks:
    username: str
    tasks_submitted: int = 0
    now_validated: int = 0
    now_awaiting_validation: int = 0
    now_needs_more_mapping: int = 0
    sample_tasks: Tuple[int, ...] = ()


@dataclass(frozen=True)
class TaskRef:
    task_id: int
    times_invalidated: int = 0


@dataclass(frozen=True)
class ProjectTasksEvidence(EvidenceBase):
    """Task-level picture of one project: who mapped what, and what needs work."""

    status: DomainStatus
    project_id: int
    operation: str = TASKS_OPERATION
    mappers_total: Optional[int] = None
    mappers: Tuple[MapperTasks, ...] = ()
    awaiting_validation_total: Optional[int] = None
    awaiting_validation: Tuple[TaskRef, ...] = ()
    needs_more_mapping_total: Optional[int] = None
    needs_more_mapping: Tuple[TaskRef, ...] = ()
    ever_invalidated_total: Optional[int] = None
    # Whole-project counts, so "how many are left to map?" routed here still
    # gets the exact numbers, not just the lists below.
    counts: Optional[TaskCounts] = None
    provenance: str = TASKS_PROVENANCE

    _CITATION_KIND = "tasks"
    _CITATION_TITLE = "Project {id} tasks"
    _CITATION_HEADING = "project_tasks"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/task.py",
        "symbol": "Task, TaskHistory",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    @staticmethod
    def _task_list(
        label: str, total: Optional[int], refs: Tuple[TaskRef, ...]
    ) -> List[str]:
        if total is None:
            return []
        if not refs:
            return [f"{label}: none"]
        head = f"{label}: {total}"
        if total > len(refs):
            head += f" (lowest task ids first, showing {len(refs)})"
        ids = ", ".join(
            f"#{ref.task_id}"
            + (
                f" (invalidated {ref.times_invalidated}x)"
                if ref.times_invalidated
                else ""
            )
            for ref in refs
        )
        return [head, f"  tasks: {ids}"]

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.counts is not None:
            lines.append(f"tasks_in_short: {self.counts.in_short()}")
        if self.mappers:
            label = "mappers (most tasks submitted first"
            if self.mappers_total is not None and self.mappers_total > len(
                self.mappers
            ):
                label += f", showing {len(self.mappers)} of {self.mappers_total})"
            else:
                label += f", complete list, {len(self.mappers)} items)"
            lines.append(label + ":")
            for position, row in enumerate(self.mappers, start=1):
                line = (
                    f"{position}. {quoted(row.username, 64)}"
                    f" | tasks submitted as mapped: {row.tasks_submitted}"
                    f" | now validated: {row.now_validated}"
                    f" | now awaiting validation: {row.now_awaiting_validation}"
                    f" | now sent back for more mapping: {row.now_needs_more_mapping}"
                )
                if row.sample_tasks:
                    sample = ", ".join(f"#{task}" for task in row.sample_tasks)
                    more = row.tasks_submitted - len(row.sample_tasks)
                    line += f" | e.g. tasks {sample}" + (
                        f" (+{more} more)" if more > 0 else ""
                    )
                lines.append(line)
        elif self.mappers_total == 0:
            lines.append("mappers: nobody has submitted a task as mapped yet")
        lines.extend(
            self._task_list(
                "tasks_awaiting_validation_now",
                self.awaiting_validation_total,
                self.awaiting_validation,
            )
        )
        lines.extend(
            self._task_list(
                "tasks_needing_more_mapping_now (invalidated)",
                self.needs_more_mapping_total,
                self.needs_more_mapping,
            )
        )
        if self.ever_invalidated_total is not None:
            lines.append(
                "tasks_invalidated_at_least_once_ever: "
                f"{self.ever_invalidated_total} (history, including tasks fixed since)"
            )
        return lines


async def _tasks_in_status(project_id: int, statuses: List[int], db: Any):
    rows = await db.fetch_all(
        query=_TASKS_IN_STATUS_QUERY,
        values={"project_id": project_id, "statuses": statuses, "limit": _MAX_TASK_IDS},
    )
    refs = tuple(
        TaskRef(
            task_id=int(_attr(row, "task_id")),
            times_invalidated=_int_or_zero(_attr(row, "times_invalidated")),
        )
        for row in rows or []
        if _attr(row, "task_id") is not None
    )
    total = _int_or_zero(_attr(rows[0], "in_status_total")) if rows else 0
    return total, refs


async def get_project_tasks_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectTasksEvidence:
    """Authorized read-only task-level summary for one project."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectTasksEvidence(status=status, project_id=project_id)

    try:
        mapper_rows = await db.fetch_all(
            query=_MAPPERS_QUERY,
            values={
                "project_id": project_id,
                "validated": VALIDATED,
                "mapped": MAPPED,
                "locked_for_validation": LOCKED_FOR_VALIDATION,
                "invalidated": INVALIDATED,
                "limit": _MAX_MAPPERS,
            },
        )
        awaiting_total, awaiting = await _tasks_in_status(
            project_id, [MAPPED, LOCKED_FOR_VALIDATION], db
        )
        needs_total, needs = await _tasks_in_status(project_id, [INVALIDATED], db)
        ever = await db.fetch_one(
            query=_EVER_INVALIDATED_QUERY, values={"project_id": project_id}
        )
        counts, _as_of = await cached_task_counts(project_id, db)
    except Exception:
        logger.exception(f"project {project_id} task summary fetch failed")
        return ProjectTasksEvidence(status="UNAVAILABLE", project_id=project_id)

    mappers = tuple(
        MapperTasks(
            username=str(_attr(row, "username")),
            tasks_submitted=_int_or_zero(_attr(row, "tasks_submitted")),
            now_validated=_int_or_zero(_attr(row, "now_validated")),
            now_awaiting_validation=_int_or_zero(_attr(row, "now_awaiting_validation")),
            now_needs_more_mapping=_int_or_zero(_attr(row, "now_needs_more_mapping")),
            sample_tasks=tuple(
                int(task)
                for task in (_attr(row, "sample_tasks") or [])
                if _int_or_none(task) is not None
            ),
        )
        for row in mapper_rows or []
        if _attr(row, "username")
    )
    mappers_total = (
        _int_or_zero(_attr(mapper_rows[0], "mappers_total")) if mapper_rows else 0
    )
    return ProjectTasksEvidence(
        status="OK",
        project_id=project_id,
        mappers_total=mappers_total,
        mappers=mappers,
        awaiting_validation_total=awaiting_total,
        awaiting_validation=awaiting,
        needs_more_mapping_total=needs_total,
        needs_more_mapping=needs,
        ever_invalidated_total=_int_or_zero(_attr(ever, "n")),
        counts=counts,
    )
