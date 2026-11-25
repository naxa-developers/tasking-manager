from __future__ import annotations

from typing import Any, Iterable, Optional, Set, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.evidence import DomainStatus

_VISIBILITY_QUERY = """
    SELECT id, status, private
    FROM projects
    WHERE id = ANY(:project_ids)
"""


async def can_read_project(user_id: int, project_id: int, db: Any) -> Optional[Any]:
    """Return the project row if user_id may read it, else None."""
    from backend.exceptions import NotFound
    from backend.services.project_service import ProjectService

    try:
        project = await ProjectService.get_project_by_id(project_id, db)
    except NotFound:
        return None
    except Exception:
        return None
    if project is None:
        return None
    try:
        if await ProjectService.can_user_read_project(project, user_id, db):
            return project
    except Exception:
        return None
    return None


async def readable_project_ids(
    user_id: int, project_ids: Iterable[Any], db: Any
) -> Set[int]:
    """The subset of ``project_ids`` that ``user_id`` may read.

    For list operations whose backend source is not visibility-scoped. One
    query loads the visibility fields; each row then goes through the same
    ``can_user_read_project`` gate as a single-project read, which answers
    public published projects without further queries. A project whose check
    errors is left out. A failure of the query itself propagates, so callers
    fail closed.
    """
    from backend.services.project_service import ProjectService

    wanted = sorted(
        {pid for pid in (_int_or_none(raw) for raw in project_ids) if pid is not None}
    )
    if not wanted:
        return set()
    rows = await db.fetch_all(query=_VISIBILITY_QUERY, values={"project_ids": wanted})
    readable: Set[int] = set()
    for row in rows or []:
        project_id = _int_or_none(_attr(row, "id"))
        if project_id is None:
            continue
        try:
            if await ProjectService.can_user_read_project(row, user_id, db):
                readable.add(project_id)
        except Exception:
            logger.exception(f"visibility check failed for project {project_id}")
    return readable


async def authorize_project(
    user_id: int, project_id: int, db: Any
) -> Tuple[DomainStatus, Optional[Any]]:
    """Auth-first gate: (status, project); project is set only when status OK."""
    try:
        project = await can_read_project(user_id, project_id, db)
    except Exception:
        logger.exception(f"domain auth check failed for project {project_id}")
        return "NOT_FOUND", None
    if project is not None:
        return "OK", project

    try:
        from backend.exceptions import NotFound
        from backend.services.project_service import ProjectService

        await ProjectService.exists(project_id, db)
        return "UNAUTHORIZED", None
    except NotFound:
        return "NOT_FOUND", None
    except Exception:
        logger.exception(f"domain existence check failed for project {project_id}")
        return "NOT_FOUND", None
