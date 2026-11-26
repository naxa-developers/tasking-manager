from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_zero, _iso_day
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted

CONTRIBUTIONS_OPERATION = "get_project_contributions"
CONTRIBUTIONS_PROVENANCE = "task_history state changes (who did what, per day)"

_MAX_CONTRIBUTORS = 20
_MAX_DAYS = 14

# Credit comes from the history of state changes, not tasks.mapped_by: an
# invalidation clears mapped_by, but the mapper still did the work.
_CREDIT_FILTER = """
    th.project_id = :project_id
    AND th.action = 'STATE_CHANGE'
    AND th.action_text IN ('MAPPED', 'VALIDATED', 'BADIMAGERY')
"""

_CONTRIBUTORS_QUERY = f"""
    SELECT u.username,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'MAPPED') AS mapped,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'VALIDATED') AS validated,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'BADIMAGERY') AS bad_imagery,
           COUNT(DISTINCT th.task_id) AS tasks,
           COUNT(*) OVER () AS contributors_total
    FROM task_history th
    JOIN users u ON u.id = th.user_id
    WHERE {_CREDIT_FILTER}
    GROUP BY u.username
    ORDER BY COUNT(DISTINCT th.task_id) DESC, u.username ASC
    LIMIT :limit
"""

_YOU_QUERY = f"""
    SELECT COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'MAPPED') AS mapped,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'VALIDATED') AS validated,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'BADIMAGERY') AS bad_imagery,
           COUNT(DISTINCT th.task_id) AS tasks
    FROM task_history th
    WHERE {_CREDIT_FILTER} AND th.user_id = :user_id
"""

# Days with any state change, newest first: how many distinct tasks were marked
# mapped, validated and sent back that day.
_DAYS_QUERY = """
    SELECT date(th.action_date) AS day,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'MAPPED') AS mapped,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'VALIDATED') AS validated,
           COUNT(DISTINCT th.task_id) FILTER (WHERE th.action_text = 'INVALIDATED') AS invalidated,
           COUNT(*) OVER () AS days_total
    FROM task_history th
    WHERE th.project_id = :project_id AND th.action = 'STATE_CHANGE'
    GROUP BY date(th.action_date)
    ORDER BY day DESC
    LIMIT :limit
"""


@dataclass(frozen=True)
class Contributor:
    username: str
    mapped: int = 0
    validated: int = 0
    bad_imagery: int = 0
    total: int = 0


@dataclass(frozen=True)
class ContributionDay:
    date: str
    mapped: int = 0
    validated: int = 0
    invalidated: int = 0


@dataclass(frozen=True)
class ProjectContributionsEvidence(EvidenceBase):
    """Who contributed to one project, and on which days."""

    status: DomainStatus
    project_id: int
    operation: str = CONTRIBUTIONS_OPERATION
    contributors_total: Optional[int] = None
    contributors: Tuple[Contributor, ...] = ()
    days_total: Optional[int] = None
    days: Tuple[ContributionDay, ...] = ()
    you: Optional[Contributor] = None
    provenance: str = CONTRIBUTIONS_PROVENANCE

    _CITATION_KIND = "contributions"
    _CITATION_TITLE = "Project {id} contributors"
    _CITATION_HEADING = "project_contributors"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/task.py",
        "symbol": "TaskHistory",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    @staticmethod
    def _counts(c: Contributor) -> str:
        return (
            f"tasks mapped: {c.mapped} | tasks validated: {c.validated}"
            f" | marked bad imagery: {c.bad_imagery}"
        )

    def _body_lines(self) -> List[str]:
        lines: List[str] = [
            "counting: distinct tasks each person marked mapped, validated or bad "
            "imagery, ever (a mapper keeps credit if the task was later sent back)"
        ]
        if self.contributors:
            label = "contributors (most tasks first"
            total = self.contributors_total or len(self.contributors)
            if total > len(self.contributors):
                label += f", showing {len(self.contributors)} of {total})"
            else:
                label += f", complete list, {total} items)"
            lines.append(label + ":")
            for position, c in enumerate(self.contributors, start=1):
                lines.append(
                    f"{position}. {quoted(c.username, 64)} | {self._counts(c)}"
                )
        else:
            lines.append("contributors: nobody has mapped or validated a task yet")
        if self.you is not None:
            if self.you.total:
                lines.append(f"your_contribution: {self._counts(self.you)}")
            else:
                lines.append(
                    "your_contribution: you have not mapped or validated a task here yet"
                )
        if self.days:
            label = "activity_by_day (newest first, days with any change"
            if self.days_total and self.days_total > len(self.days):
                label += f", showing {len(self.days)} of {self.days_total} active days)"
            else:
                label += ")"
            lines.append(label + ":")
            lines.extend(
                f"- {day.date}: {day.mapped} marked mapped, {day.validated} validated,"
                f" {day.invalidated} sent back"
                for day in self.days
            )
        return lines


async def get_project_contributions_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectContributionsEvidence:
    """Authorized read-only contributor summary for one project."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectContributionsEvidence(status=status, project_id=project_id)

    values = {"project_id": project_id}
    try:
        rows = await db.fetch_all(
            query=_CONTRIBUTORS_QUERY, values={**values, "limit": _MAX_CONTRIBUTORS}
        )
        you_row = await db.fetch_one(
            query=_YOU_QUERY, values={**values, "user_id": user_id}
        )
        day_rows = await db.fetch_all(
            query=_DAYS_QUERY, values={**values, "limit": _MAX_DAYS}
        )
    except Exception:
        logger.exception(f"project {project_id} contributions fetch failed")
        return ProjectContributionsEvidence(status="UNAVAILABLE", project_id=project_id)

    def _contributor(row: Any, username: str) -> Contributor:
        return Contributor(
            username=username,
            mapped=_int_or_zero(_attr(row, "mapped")),
            validated=_int_or_zero(_attr(row, "validated")),
            bad_imagery=_int_or_zero(_attr(row, "bad_imagery")),
            total=_int_or_zero(_attr(row, "tasks")),
        )

    contributors = tuple(
        _contributor(row, str(_attr(row, "username")))
        for row in rows or []
        if _attr(row, "username")
    )
    days = tuple(
        ContributionDay(
            date=_iso_day(_attr(row, "day")),
            mapped=_int_or_zero(_attr(row, "mapped")),
            validated=_int_or_zero(_attr(row, "validated")),
            invalidated=_int_or_zero(_attr(row, "invalidated")),
        )
        for row in day_rows or []
        if _iso_day(_attr(row, "day"))
    )
    return ProjectContributionsEvidence(
        status="OK",
        project_id=project_id,
        contributors_total=(
            _int_or_zero(_attr(rows[0], "contributors_total")) if rows else 0
        ),
        contributors=contributors,
        days_total=_int_or_zero(_attr(day_rows[0], "days_total")) if day_rows else 0,
        days=days,
        you=_contributor(you_row, "you") if you_row is not None else None,
    )
