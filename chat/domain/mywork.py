from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.evidence import DomainStatus, EvidenceBase
from chat.domain.links import task_url

MYWORK_OPERATION = "get_my_work"
MYWORK_PROVENANCE = "tasks.locked_by + task_history (lock times)"

_LOCK_LABELS = {1: "locked by you for mapping", 3: "locked by you for validation"}

# The asker's current locks with when each lock was taken or last extended.
_LOCKS_QUERY = """
    SELECT t.id, t.project_id, t.task_status,
           (
               SELECT MAX(th.action_date) FROM task_history th
               WHERE th.project_id = t.project_id AND th.task_id = t.id
                 AND th.user_id = :user_id
                 AND th.action IN ('LOCKED_FOR_MAPPING', 'LOCKED_FOR_VALIDATION',
                                   'EXTENDED_FOR_MAPPING', 'EXTENDED_FOR_VALIDATION')
           ) AS locked_since
    FROM tasks t
    WHERE t.locked_by = :user_id
    ORDER BY t.project_id ASC, t.id ASC
"""


def _minute(value: Any) -> str:
    return value.strftime("%Y-%m-%d %H:%M UTC") if hasattr(value, "strftime") else ""


async def _unlock_delta() -> Optional[datetime.timedelta]:
    """TM's auto-unlock period (TM_TASK_AUTOUNLOCK_AFTER, default 2h)."""
    try:
        from backend.models.postgis.task import Task

        delta = await Task.auto_unlock_delta()
        return delta if isinstance(delta, datetime.timedelta) else None
    except Exception:
        return None


@dataclass(frozen=True)
class LockedTask:
    project_id: Optional[int]
    task_id: Any
    lock: str
    locked_since: str = ""
    expires: str = ""


@dataclass(frozen=True)
class MyWorkEvidence(EvidenceBase):
    """The tasks the asker has locked right now."""

    status: DomainStatus
    user_id: int
    operation: str = MYWORK_OPERATION
    tasks: Tuple[LockedTask, ...] = ()
    provenance: str = MYWORK_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "work"
    _CITATION_TITLE = "User locked tasks"
    _CITATION_HEADING = "my_work"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/task.py",
        "symbol": "Task.locked_by",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def project_ids(self) -> Tuple[int, ...]:
        return tuple(t.project_id for t in self.tasks if isinstance(t.project_id, int))

    def _body_lines(self) -> List[str]:
        # Lead with a direct second-person answer: small models copy a plain
        # statement far more reliably than they attribute a structured line.
        if not self.tasks:
            return ["you have no task locked right now"]
        noun = "1 task" if len(self.tasks) == 1 else f"{len(self.tasks)} tasks"
        lines = [f"you have {noun} locked right now:"]
        for position, task in enumerate(self.tasks, start=1):
            parts = [f"task #{task.task_id} in project #{task.project_id}", task.lock]
            if task.locked_since:
                parts.append(f"since {task.locked_since}")
            if task.expires:
                parts.append(f"lock expires about {task.expires} unless extended")
            if isinstance(task.project_id, int) and task.task_id is not None:
                parts.append(task_url(task.project_id, int(task.task_id)))
            lines.append(f"{position}. " + " | ".join(parts))
        return lines


async def get_mywork_evidence(user_id: int, db: Any) -> MyWorkEvidence:
    """User-scoped read-only fetch of the asker's locked tasks."""
    try:
        rows = await db.fetch_all(query=_LOCKS_QUERY, values={"user_id": user_id})
    except Exception:
        logger.exception(f"user {user_id} locked-tasks fetch failed")
        return MyWorkEvidence(status="UNAVAILABLE", user_id=user_id)

    delta = await _unlock_delta()
    tasks = []
    for row in rows or []:
        since = _attr(row, "locked_since")
        status = _int_or_none(_attr(row, "task_status"))
        tasks.append(
            LockedTask(
                project_id=_int_or_none(_attr(row, "project_id")),
                task_id=_attr(row, "id"),
                lock=_LOCK_LABELS.get(status, "locked by you"),
                locked_since=_minute(since),
                expires=_minute(since + delta) if since is not None and delta else "",
            )
        )
    return MyWorkEvidence(status="OK", user_id=user_id, tasks=tuple(tasks))
