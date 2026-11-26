"""Find the project a question means when it gives a name, or no project at all.

Only projects the asker can read are ever named: candidates go through the
same visibility check as every other piece of evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from chat.domain._rows import _attr, _int_or_none
from chat.domain.auth import readable_project_ids
from chat.domain.evidence import quoted

_MAX_CANDIDATES = 5
_STATUS = {0: "archived", 1: "published", 2: "draft"}

_BY_NAME_QUERY = """
    SELECT p.id, pi.name, p.status, (lower(pi.name) = lower(:name)) AS exact
    FROM project_info pi
    JOIN projects p ON p.id = pi.project_id
    WHERE pi.name ILIKE :pattern ESCAPE '\\'
    ORDER BY (lower(pi.name) = lower(:name)) DESC, (p.status = 1) DESC, p.id DESC
    LIMIT 40
"""

# The asker's own recent projects, to offer when a question needs a project
# but names none: tasks they touched, newest first.
_RECENT_QUERY = """
    SELECT th.project_id AS id, MAX(th.action_date) AS last_seen
    FROM task_history th
    WHERE th.user_id = :user_id
    GROUP BY th.project_id
    ORDER BY last_seen DESC
    LIMIT 20
"""

_NAMES_QUERY = """
    SELECT p.id, COALESCE(pi_locale.name, pi_default.name) AS name, p.status
    FROM projects p
    LEFT JOIN project_info pi_locale
        ON pi_locale.project_id = p.id AND pi_locale.locale = 'en'
    LEFT JOIN project_info pi_default
        ON pi_default.project_id = p.id AND pi_default.locale = p.default_locale
    WHERE p.id = ANY(:ids)
"""


def _like_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@dataclass(frozen=True)
class Candidate:
    project_id: int
    name: str
    status: Optional[str] = None

    def render(self) -> str:
        label = f"#{self.project_id} {quoted(self.name, 80)}"
        return f"{label} ({self.status})" if self.status else label


@dataclass(frozen=True)
class Resolution:
    """The project id to use, or the lines to show when there is no single one."""

    project_id: Optional[int]
    lines: Tuple[str, ...]


async def resolve_project_name(user_id: int, name: str, db: Any) -> Resolution:
    """Resolve a project name to one readable project, or explain why not."""
    wanted = (name or "").strip()
    if not wanted:
        return Resolution(None, ())
    rows = await db.fetch_all(
        query=_BY_NAME_QUERY, values={"name": wanted, "pattern": _like_pattern(wanted)}
    )
    readable = await readable_project_ids(
        user_id, [_attr(r, "id") for r in rows or []], db
    )

    seen = set()
    candidates: List[Tuple[bool, Candidate]] = []
    for row in rows or []:
        project_id = _int_or_none(_attr(row, "id"))
        if project_id is None or project_id in seen or project_id not in readable:
            continue
        seen.add(project_id)
        candidates.append(
            (
                bool(_attr(row, "exact")),
                Candidate(
                    project_id,
                    str(_attr(row, "name") or ""),
                    _STATUS.get(_int_or_none(_attr(row, "status"))),
                ),
            )
        )

    exact = [c for is_exact, c in candidates if is_exact]
    chosen = exact if len(exact) == 1 else [c for _, c in candidates]
    if len(chosen) == 1:
        match = chosen[0]
        return Resolution(
            match.project_id,
            (
                f"project_lookup: the name {quoted(wanted, 80)} matched {match.render()}",
            ),
        )
    if not chosen:
        return Resolution(
            None,
            (
                f"project_lookup: no project you can see has a name like {quoted(wanted, 80)};"
                " ask for the project number (tasks.hotosm.org/projects/<number>)",
            ),
        )
    shown = chosen[:_MAX_CANDIDATES]
    more = f" (+{len(chosen) - len(shown)} more)" if len(chosen) > len(shown) else ""
    return Resolution(
        None,
        (
            f"project_lookup: several projects match {quoted(wanted, 80)}; ask which one is meant:",
            *(f"- {c.render()}" for c in shown),
            *((f"- {more.strip()}",) if more else ()),
        ),
    )


async def recent_projects_lines(user_id: int, db: Any) -> Tuple[str, ...]:
    """Lines offering the asker's recent readable projects to choose from."""
    rows = await db.fetch_all(query=_RECENT_QUERY, values={"user_id": user_id})
    ordered = [_int_or_none(_attr(r, "id")) for r in rows or []]
    readable = await readable_project_ids(user_id, ordered, db)
    ids = [pid for pid in ordered if pid in readable][:_MAX_CANDIDATES]
    if not ids:
        return (
            "which_project: this question needs a project; ask for its number "
            "(tasks.hotosm.org/projects/<number>)",
        )
    names = {
        _int_or_none(_attr(r, "id")): r
        for r in await db.fetch_all(query=_NAMES_QUERY, values={"ids": ids}) or []
    }
    options = [
        Candidate(
            pid,
            str(_attr(names.get(pid), "name") or ""),
            _STATUS.get(_int_or_none(_attr(names.get(pid), "status"))),
        ).render()
        for pid in ids
    ]
    return (
        "which_project: this question needs a project but none was named; ask which"
        " one, offering the asker's recent projects:",
        *(f"- {option}" for option in options),
    )
