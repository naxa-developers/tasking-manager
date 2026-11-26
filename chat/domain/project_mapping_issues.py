from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _int_or_zero, _iso_day
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, safe_value

MAPPING_ISSUES_OPERATION = "get_project_mapping_issues"
MAPPING_ISSUES_PROVENANCE = "task_mapping_issues (recorded by validators)"

# Per-op prompt-size guards.
_MAX_CATEGORIES = 15
_MAX_RECENT = 10

# Validators record mapping issues, with a category and a count, when they
# validate or invalidate a task. Each row hangs off the task_history entry of
# that validation, which carries the project and task.
_ISSUES_FROM = """
    FROM task_mapping_issues tmi
    JOIN task_history th ON th.id = tmi.task_history_id
    JOIN mapping_issue_categories mic ON mic.id = tmi.mapping_issue_category_id
    WHERE th.project_id = :project_id
"""

_TOTALS_QUERY = (
    """
    SELECT COALESCE(SUM(tmi.count), 0) AS issues,
           COUNT(DISTINCT th.task_id) AS tasks
    """
    + _ISSUES_FROM
)

_BY_CATEGORY_QUERY = (
    """
    SELECT mic.name AS category,
           SUM(tmi.count) AS issues,
           COUNT(DISTINCT th.task_id) AS tasks
    """
    + _ISSUES_FROM
    + """
    GROUP BY mic.name
    ORDER BY issues DESC, mic.name
    """
)

_RECENT_QUERY = (
    """
    SELECT th.task_id, mic.name AS category, tmi.count, th.action_date
    """
    + _ISSUES_FROM
    + """
    ORDER BY th.action_date DESC, tmi.id DESC
    LIMIT :limit
    """
)


@dataclass(frozen=True)
class MappingIssueEntry:
    task_id: Optional[int]
    category: Optional[str] = None
    count: int = 0
    recorded_on: str = ""


@dataclass(frozen=True)
class ProjectMappingIssuesEvidence(EvidenceBase):
    """Mapping issues validators flagged on one project's tasks."""

    status: DomainStatus
    project_id: int
    operation: str = MAPPING_ISSUES_OPERATION
    issues_total: Optional[int] = None
    tasks_affected: Optional[int] = None
    by_category: Tuple[Tuple[str, int, int], ...] = ()
    recent: Tuple[MappingIssueEntry, ...] = ()
    provenance: str = MAPPING_ISSUES_PROVENANCE

    _CITATION_KIND = "mapping_issues"
    _CITATION_TITLE = "Project {id} mapping issues"
    _CITATION_HEADING = "project_mapping_issues"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/task.py",
        "symbol": "TaskMappingIssue",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        if not self.issues_total:
            return ["mapping_issues: none recorded by validators"]
        lines = [
            f"mapping_issues_recorded_by_validators: {self.issues_total} issues "
            f"on {self.tasks_affected or 0} tasks (history: every validation pass, "
            "including tasks fixed since)"
        ]
        if self.by_category:
            shown = self.by_category[:_MAX_CATEGORIES]
            label = "mapping_issues_by_category"
            if len(self.by_category) > len(shown):
                label += f" (top {len(shown)} of {len(self.by_category)})"
            else:
                label += f" (complete list, {len(shown)} items)"
            lines.append(label + ":")
            lines.extend(
                f"{position}. {safe_value(name, 64)}: {issues} issues on {tasks} tasks"
                for position, (name, issues, tasks) in enumerate(shown, start=1)
            )
        if self.recent:
            lines.append(f"latest_mapping_issues (newest {len(self.recent)}):")
            for position, entry in enumerate(self.recent, start=1):
                parts = [f"task #{entry.task_id}"]
                if entry.category:
                    parts.append(safe_value(entry.category, 64))
                parts.append(f"{entry.count} issues")
                if entry.recorded_on:
                    parts.append(entry.recorded_on)
                lines.append(f"{position}. " + " | ".join(parts))
        return lines


async def get_project_mapping_issues_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectMappingIssuesEvidence:
    """Authorized read-only summary of validator-flagged issues on one project."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectMappingIssuesEvidence(status=status, project_id=project_id)

    values = {"project_id": project_id}
    try:
        totals = await db.fetch_one(query=_TOTALS_QUERY, values=values)
        category_rows = await db.fetch_all(query=_BY_CATEGORY_QUERY, values=values)
        recent_rows = await db.fetch_all(
            query=_RECENT_QUERY, values={**values, "limit": _MAX_RECENT}
        )
    except Exception:
        logger.exception(f"project {project_id} mapping issues fetch failed")
        return ProjectMappingIssuesEvidence(status="UNAVAILABLE", project_id=project_id)

    by_category = tuple(
        (
            str(_attr(row, "category")),
            _int_or_zero(_attr(row, "issues")),
            _int_or_zero(_attr(row, "tasks")),
        )
        for row in category_rows or []
        if _attr(row, "category")
    )
    recent = tuple(
        MappingIssueEntry(
            task_id=_int_or_none(_attr(row, "task_id")),
            category=_attr(row, "category"),
            count=_int_or_zero(_attr(row, "count")),
            recorded_on=_iso_day(_attr(row, "action_date")),
        )
        for row in recent_rows or []
    )
    return ProjectMappingIssuesEvidence(
        status="OK",
        project_id=project_id,
        issues_total=_int_or_zero(_attr(totals, "issues")),
        tasks_affected=_int_or_zero(_attr(totals, "tasks")),
        by_category=by_category,
        recent=recent,
    )
