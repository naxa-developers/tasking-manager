from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.auth import readable_project_ids
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted

FAVORITES_OPERATION = "get_user_favorites"
FAVORITES_PROVENANCE = "project_favorites (the asker's saved projects)"

# One query with names. TM's UserService.get_projects_favorited builds a full
# admin DTO per favourite (about ten queries each, AOI geometry included) and
# never fills project_info, so names never reached the answer.
_FAVORITES_QUERY = """
    SELECT pf.project_id,
           COALESCE(pi_locale.name, pi_default.name) AS name
    FROM project_favorites pf
    JOIN projects p ON p.id = pf.project_id
    LEFT JOIN project_info pi_locale
        ON pi_locale.project_id = p.id AND pi_locale.locale = 'en'
    LEFT JOIN project_info pi_default
        ON pi_default.project_id = p.id AND pi_default.locale = p.default_locale
    WHERE pf.user_id = :user_id
    ORDER BY pf.project_id DESC
"""

_IS_FAVORITE_QUERY = """
    SELECT EXISTS (
        SELECT 1 FROM project_favorites
        WHERE project_id = :project_id AND user_id = :user_id
    ) AS favorite
"""

# Per-op prompt-size guard for the favorites list.
_MAX_FAVORITES = 20


@dataclass(frozen=True)
class FavoriteProject:
    project_id: Optional[int]
    name: Optional[str] = None


@dataclass(frozen=True)
class FavoritesEvidence(EvidenceBase):
    """The asker's favorite (saved) projects — asker-only by design."""

    status: DomainStatus
    user_id: int
    operation: str = FAVORITES_OPERATION
    favorite_projects_total: Optional[int] = None
    favorite_projects: Tuple[FavoriteProject, ...] = ()
    project_is_favorite: Optional[bool] = None
    favorite_status_project_id: Optional[int] = None
    provenance: str = FAVORITES_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "favorites"
    _CITATION_TITLE = "User {id} favorite projects"
    _CITATION_HEADING = "user_favorites"
    _CITATION_SOURCE = {
        "path": "backend/services/users/user_service.py",
        "symbol": "UserService.get_projects_favorited",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def project_ids(self) -> Tuple[int, ...]:
        ids = [p.project_id for p in self.favorite_projects if p.project_id is not None]
        if self.favorite_status_project_id is not None:
            ids.append(self.favorite_status_project_id)
        return tuple(ids)

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.favorite_projects_total is not None:
            lines.append(f"favorite_projects_total: {self.favorite_projects_total}")
        if self.project_is_favorite is not None:
            answer = "yes" if self.project_is_favorite else "no"
            lines.append(
                f"project_{self.favorite_status_project_id}_is_favorite: {answer}"
            )
        if self.favorite_projects:
            shown = self.favorite_projects[:_MAX_FAVORITES]
            label = "favorite_projects (newest projects first"
            if (
                self.favorite_projects_total is not None
                and self.favorite_projects_total > len(shown)
            ):
                label += f", showing {len(shown)} of {self.favorite_projects_total})"
            else:
                label += f", complete list, {len(shown)} items)"
            lines.append(label + ":")
            for position, project in enumerate(shown, start=1):
                name = quoted(project.name, 80) if project.name else ""
                line = f"{position}. #{project.project_id}"
                if name:
                    line += f" {name}"
                lines.append(line)
        elif self.favorite_projects_total == 0:
            lines.append("favorite_projects: none yet")
        return lines


async def get_favorites_evidence(
    user_id: int, project_id: Optional[int], db: Any
) -> FavoritesEvidence:
    """Read-only favourites of the asker, limited to projects they can read."""
    try:
        rows = await db.fetch_all(query=_FAVORITES_QUERY, values={"user_id": user_id})
        ids = [_int_or_none(_attr(row, "project_id")) for row in rows or []]
        check = [pid for pid in ids if pid is not None]
        if project_id is not None:
            check.append(int(project_id))
        readable = await readable_project_ids(user_id, check, db)
    except Exception:
        logger.exception(f"user {user_id} favorites fetch failed")
        return FavoritesEvidence(status="UNAVAILABLE", user_id=user_id)

    favorites = [
        FavoriteProject(project_id=pid, name=_attr(row, "name"))
        for row, pid in zip(rows or [], ids)
        if pid is not None and pid in readable
    ]

    is_favorite: Optional[bool] = None
    # Only for a project the asker can read: otherwise say nothing about it.
    if project_id is not None and int(project_id) in readable:
        try:
            row = await db.fetch_one(
                query=_IS_FAVORITE_QUERY,
                values={"project_id": int(project_id), "user_id": user_id},
            )
            is_favorite = bool(_attr(row, "favorite"))
        except Exception:
            logger.exception(f"user {user_id} favorite status check failed")

    return FavoritesEvidence(
        status="OK",
        user_id=user_id,
        favorite_projects_total=len(favorites),
        favorite_projects=tuple(favorites[:_MAX_FAVORITES]),
        project_is_favorite=is_favorite,
        favorite_status_project_id=int(project_id) if is_favorite is not None else None,
    )
