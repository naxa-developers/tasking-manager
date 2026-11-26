"""One vocabulary for task counts, shared by every op that reports them.

"Mapped" used to mean five different things across ops (the stored counter of
tasks *currently* in MAPPED, mapped-or-validated progress, a mapper's current
credit, ...). Ops now read one live status breakdown and render it with the
labels below, each with its meaning spelled out, so a fully validated project
can never be reported as "0 mapped".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from chat.domain._rows import _attr, _int_or_none, _int_or_zero

# backend.models.postgis.statuses.TaskStatus
READY, LOCKED_FOR_MAPPING, MAPPED, LOCKED_FOR_VALIDATION = 0, 1, 2, 3
VALIDATED, INVALIDATED, BADIMAGERY = 4, 5, 6

# What a task in each status means to a TM user.
STATUS_LABELS: Dict[int, str] = {
    READY: "ready to map",
    LOCKED_FOR_MAPPING: "being mapped right now",
    MAPPED: "mapped (awaiting validation)",
    LOCKED_FOR_VALIDATION: "being validated right now",
    VALIDATED: "validated",
    INVALIDATED: "needs more mapping (invalidated)",
    BADIMAGERY: "marked bad imagery",
}

STATUS_BREAKDOWN_QUERY = """
    SELECT task_status, COUNT(*) AS n
    FROM tasks
    WHERE project_id = :project_id
    GROUP BY task_status
"""


def status_label(value: Any) -> Optional[str]:
    return STATUS_LABELS.get(_int_or_none(value))


def _tasks(n: int) -> str:
    return f"{n} task" if n == 1 else f"{n} tasks"


@dataclass(frozen=True)
class TaskCounts:
    """Live task counts for one project, by current status."""

    by_status: Dict[int, int]

    @classmethod
    def from_rows(cls, rows: Any) -> "TaskCounts":
        counts: Dict[int, int] = {}
        for row in rows or []:
            status = _int_or_none(_attr(row, "task_status"))
            if status is not None:
                counts[status] = counts.get(status, 0) + _int_or_zero(_attr(row, "n"))
        return cls(by_status=counts)

    def _n(self, *statuses: int) -> int:
        return sum(self.by_status.get(status, 0) for status in statuses)

    @property
    def total(self) -> int:
        return sum(self.by_status.values())

    @property
    def left_to_map(self) -> int:
        """Not mapped yet: ready, sent back for more mapping, or being mapped now.

        Bad imagery is not counted: those tasks cannot be mapped.
        """
        return self._n(READY, INVALIDATED, LOCKED_FOR_MAPPING)

    @property
    def awaiting_validation(self) -> int:
        """Mapped and not yet validated, including tasks being validated now."""
        return self._n(MAPPED, LOCKED_FOR_VALIDATION)

    @property
    def mapped_or_validated(self) -> int:
        """TM's progress numerator: every task that has been mapped."""
        return self._n(MAPPED, LOCKED_FOR_VALIDATION, VALIDATED)

    @property
    def mappable(self) -> int:
        """Tasks that count towards progress (bad imagery is excluded)."""
        return self.total - self._n(BADIMAGERY)

    def _percent(self, numerator: int) -> int:
        # Same arithmetic as Project.calculate_tasks_percent: integer percent
        # of the tasks that are not bad imagery.
        if self.mappable <= 0:
            return 0
        return int(numerator * 100 / self.mappable)

    @property
    def percent_mapped(self) -> int:
        # A task locked for validation was mapped; TM's stored counters keep
        # counting it as mapped while the lock lasts.
        return self._percent(self.mapped_or_validated)

    @property
    def percent_validated(self) -> int:
        return self._percent(self._n(VALIDATED))

    def in_short(self) -> str:
        """The whole breakdown as one sentence a small model can repeat as is.

        The four groups add up to the total, so no answer needs arithmetic.
        """
        if self.total == 0:
            return "this project has no tasks."
        parts = [
            f"{self.left_to_map} left to map",
            f"{self.awaiting_validation} mapped and waiting for validation",
            f"{self._n(VALIDATED)} validated",
        ]
        if self._n(BADIMAGERY):
            parts.append(f"{self._n(BADIMAGERY)} marked as bad imagery")
        return (
            f"{_tasks(self.total)} in total: {', '.join(parts)}. "
            f"Progress: {self.percent_mapped}% mapped, "
            f"{self.percent_validated}% validated."
        )

    def lines(self) -> List[str]:
        """Evidence lines; every label states exactly what it counts.

        The answer-ready numbers come first, already added up: a small model
        asked "how many tasks are left to map?" copies a line instead of
        summing statuses (which it gets wrong).
        """
        being_validated = self._n(LOCKED_FOR_VALIDATION)
        awaiting = (
            f"tasks_awaiting_validation: {self.awaiting_validation}"
            " (= left to validate: mapped, not validated yet"
        )
        awaiting += (
            f"; {being_validated} being validated right now)"
            if being_validated
            else ")"
        )
        return [
            f"in_short: {self.in_short()}",
            f"tasks_left_to_map: {self.left_to_map}"
            f" (= {self._n(READY)} ready to map"
            f" + {self._n(INVALIDATED)} needing more mapping"
            f" + {self._n(LOCKED_FOR_MAPPING)} being mapped right now;"
            " bad imagery not counted)",
            awaiting,
            f"tasks_validated: {self._n(VALIDATED)}",
            f"tasks_bad_imagery: {self._n(BADIMAGERY)}",
            f"tasks_total: {self.total}",
            f"tasks_ready_to_map: {self._n(READY)}",
            f"tasks_needing_more_mapping: {self._n(INVALIDATED)} (invalidated)",
            f"tasks_being_mapped_now: {self._n(LOCKED_FOR_MAPPING)}",
            f"tasks_mapped_or_validated: {self.mapped_or_validated}"
            " (everything mapped so far, validated or not)",
            f"percent_mapped: {self.percent_mapped}%"
            " (mapped + validated, bad imagery excluded — TM's progress bar)",
            f"percent_validated: {self.percent_validated}%",
        ]


async def fetch_task_counts(project_id: int, db: Any) -> TaskCounts:
    rows = await db.fetch_all(
        query=STATUS_BREAKDOWN_QUERY, values={"project_id": project_id}
    )
    return TaskCounts.from_rows(rows)
