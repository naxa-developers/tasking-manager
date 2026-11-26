from __future__ import annotations

import datetime
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr
from chat.domain.countries import find_country
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.project_entries import (
    ProjectEntry,
    entry_from_dto,
    filters_summary,
    render_project_entries,
)

DISCOVERY_OPERATION = "get_project_search"
DISCOVERY_PROVENANCE = "ProjectSearchService.search_projects"

_DEFAULT_EXPIRING_DAYS = 14
_MAX_EXPIRING_DAYS = 90
_RESULT_LIMIT = 8


@dataclass(frozen=True)
class ProjectSearchEvidence(EvidenceBase):
    """Permission-filtered project search results for discovery questions."""

    status: DomainStatus
    user_id: int
    operation: str = DISCOVERY_OPERATION
    filters: Tuple[Tuple[str, str], ...] = ()
    total_matches: Optional[int] = None
    projects: Tuple[ProjectEntry, ...] = ()
    # How results are ordered, and anything that differs from what was asked.
    order: str = "priority (most urgent first)"
    notes: Tuple[str, ...] = ()
    provenance: str = DISCOVERY_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "global"
    _CITATION_KIND = "projects"
    _CITATION_TITLE = "Tasking Manager project search"
    _CITATION_HEADING = "project_search"
    _CITATION_SOURCE = {
        "path": "backend/services/project_search_service.py",
        "symbol": "ProjectSearchService.search_projects",
    }
    _CITATION_ID_TEMPLATE = "tm:global:{kind}"
    _CITATION_DOC_TEMPLATE = "tasking_manager:global"

    def _scope_id(self) -> Any:
        return "tm"

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        summary = filters_summary(dict(self.filters))
        lines.append(
            f"filters_applied: {summary or 'none (published projects you can see)'}"
        )
        lines.extend(f"note: {note}" for note in self.notes)
        total = self.total_matches if self.total_matches is not None else 0
        lines.append(f"matching_projects_total: {total}")
        if self.projects:
            shown = min(len(self.projects), _RESULT_LIMIT)
            label = f"projects (ordered by {self.order}"
            label += (
                f", showing {shown} of {total})"
                if total > shown
                else ", complete list)"
            )
            lines.append(label + ":")
            lines.extend(render_project_entries(self.projects, limit=_RESULT_LIMIT))
        else:
            lines.append("projects: none matched these filters")
        return lines


_LEVEL_TO_DIFFICULTY = {
    "BEGINNER": "EASY",
    "INTERMEDIATE": "MODERATE",
    "ADVANCED": "CHALLENGING",
}


def _country_key(name: str) -> str:
    """Accent-, case- and punctuation-insensitive form of a country name."""
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    text = re.sub(r"^the\s+", "", text.strip())
    return re.sub(r"[^a-z0-9]+", "", text)


async def _resolve_country(text: str, db: Any) -> Optional[str]:
    """The country tag TM stores for the asked country, else None.

    TM's tags come from a geocoder and do not always use the same spelling as
    the question ("Ivory Coast" vs "Côte d'Ivoire"): both sides are compared
    by their canonical name and by an accent/punctuation-insensitive key.
    """
    try:
        from backend.services.tags_service import TagsService

        countries = await TagsService.get_all_countries(db)
    except Exception:
        logger.exception("country list lookup failed")
        return None
    rows = _attr(countries, "tags") or countries
    wanted = text.strip()
    if not wanted:
        return None
    wanted_canonical = find_country(f"in {wanted}") or wanted
    wanted_keys = {_country_key(wanted), _country_key(wanted_canonical)}
    try:
        for country in rows or []:
            name = str(_attr(country, "name") or country)
            canonical = find_country(f"in {name}") or name
            if wanted_keys & {_country_key(name), _country_key(canonical)}:
                return name
    except TypeError:
        return None
    return None


async def _difficulty_for_user(user_id: int, db: Any) -> Optional[str]:
    """Map the asker's mapping level to a project difficulty name."""
    try:
        from backend.services.users.user_service import UserService

        level = await UserService.get_mapping_level(user_id, db)
        name = str(_attr(level, "name") or "").upper()
    except Exception:
        logger.exception(f"user {user_id} mapping level lookup failed")
        return None
    return _LEVEL_TO_DIFFICULTY.get(name)


def _expiring_days(filters: Dict[str, str]) -> int:
    raw = filters.get("expiring_days")
    try:
        days = int(raw) if raw else _DEFAULT_EXPIRING_DAYS
    except (TypeError, ValueError):
        days = _DEFAULT_EXPIRING_DAYS
    return max(1, min(days, _MAX_EXPIRING_DAYS))


_INTERESTS_LIKE_QUERY = """
    SELECT id, name FROM interests WHERE name ILIKE :pattern ORDER BY name
"""
_INTEREST_NAMES_QUERY = "SELECT name FROM interests ORDER BY name LIMIT 40"


async def _resolve_interests(text: str, db: Any) -> Tuple[List[int], List[str]]:
    """(ids, names) of the project categories (TM "interests") a word names.

    "health" or "health-oriented" finds the "Health" category; the search then
    uses TM's own category filter instead of matching project descriptions.
    """
    word = re.sub(r"[-_ ]*(oriented|related|projects?)$", "", text.strip(), flags=re.I)
    word = word.strip(" -_%")
    if not word:
        return [], []
    rows = await db.fetch_all(
        query=_INTERESTS_LIKE_QUERY,
        values={"pattern": "%" + word.replace("%", "").replace("_", "") + "%"},
    )
    ids = [int(_attr(row, "id")) for row in rows or [] if _attr(row, "id") is not None]
    names = [str(_attr(row, "name")) for row in rows or [] if _attr(row, "name")]
    return ids, names


async def _interest_names(db: Any) -> List[str]:
    rows = await db.fetch_all(query=_INTEREST_NAMES_QUERY)
    return [str(_attr(row, "name")) for row in rows or [] if _attr(row, "name")]


def _build_search_dto(
    filters: Dict[str, str],
    country: Optional[str],
    difficulty: Optional[str],
    interests: Optional[List[int]] = None,
):
    from backend.models.dtos.project_dto import ProjectSearchDTO

    search = ProjectSearchDTO(
        preferred_locale="en",
        page=1,
        omit_map_results=True,
        country=country,
        organisation_name=filters.get("organisation") or None,
        campaign=filters.get("campaign") or None,
        difficulty=difficulty,
        text_search=filters.get("text_search") or None,
        action=filters.get("action") or None,
        interests=interests or None,
    )
    if filters.get("expiring_days"):
        days = _expiring_days(filters)
        today = datetime.date.today()
        # Due from today on: a project already past its due date has expired,
        # it is not "expiring soon".
        search.due_date_gte = today.isoformat()
        search.due_date_lte = (today + datetime.timedelta(days=days)).isoformat()
        search.order_by = "due_date"
        search.order_by_type = "ASC"
    if filters.get("short_on_mappers"):
        search.action = "map"
        search.order_by = "percent_mapped"
        search.order_by_type = "ASC"
    if not search.order_by:
        # The Explore page's default: most urgent first.
        search.order_by = "priority"
        search.order_by_type = "ASC"
    return search


def _order_label(search: Any) -> str:
    if search.order_by == "due_date":
        return "due date (soonest first)"
    if search.order_by == "percent_mapped":
        return "progress (least mapped first: the projects that most need mappers)"
    return "priority (most urgent first)"


async def _run_search(search: Any, user: Any, db: Any):
    from backend.services.project_search_service import ProjectSearchService

    try:
        return await ProjectSearchService.search_projects(search, user, db)
    except Exception as exc:
        from backend.exceptions import NotFound

        if isinstance(exc, NotFound):
            return None
        raise


async def get_project_search_evidence(
    user_id: int, project_id: Any, db: Any, filters: Optional[Dict[str, str]] = None
) -> ProjectSearchEvidence:
    """Read-only, permission-filtered project discovery for the asker."""
    filters = {k: v for k, v in (filters or {}).items() if v}
    if filters.get("expiring_days"):
        # Show the window that was actually searched.
        filters["expiring_days"] = str(_expiring_days(filters))
    notes: List[str] = []
    try:
        from backend.models.postgis.user import User as UserModel

        country = None
        if filters.get("country"):
            country = await _resolve_country(filters["country"], db)
            if country is None:
                # Never run the search without the country and present the
                # results as that country's.
                return ProjectSearchEvidence(
                    status="OK",
                    user_id=user_id,
                    filters=tuple(sorted(filters.items())),
                    total_matches=0,
                    notes=(
                        f"no project is tagged with the country {quoted(filters['country'], 60)}",
                    ),
                )
            if country != filters["country"]:
                filters["country"] = country

        difficulty = filters.get("difficulty") or None
        if filters.get("based_on_skill") and not difficulty:
            difficulty = await _difficulty_for_user(user_id, db)
            if difficulty is None:
                notes.append(
                    "could not match your mapping level to a difficulty; showing all difficulties"
                )

        interest_ids: List[int] = []
        if filters.get("interest"):
            asked = filters["interest"]
            interest_ids, interest_names = await _resolve_interests(asked, db)
            if interest_ids:
                filters["interest"] = ", ".join(interest_names)
            else:
                # Not a category: search project names and descriptions for
                # the word instead, and say which categories exist.
                filters.pop("interest")
                filters.setdefault("text_search", asked)
                known = await _interest_names(db)
                notes.append(
                    f"no project category is called {quoted(asked, 60)}; showing "
                    "projects whose name or description mention it"
                    + (
                        f". Categories: {', '.join(quoted(n, 40) for n in known)}"
                        if known
                        else ""
                    )
                )

        user = await UserModel.get_by_id(user_id, db)
        search = _build_search_dto(filters, country, difficulty, interest_ids)
        results = await _run_search(search, user, db)

        # Exact org/campaign names may miss; fall back to a text search once.
        if results is None and not search.text_search:
            fallback_key = next(
                (key for key in ("organisation", "campaign") if filters.get(key)), None
            )
            if fallback_key:
                fallback_text = filters[fallback_key]
                fallback_filters = dict(filters)
                fallback_filters.pop("organisation", None)
                fallback_filters.pop("campaign", None)
                fallback_filters["text_search"] = fallback_text
                search = _build_search_dto(
                    fallback_filters, country, difficulty, interest_ids
                )
                results = await _run_search(search, user, db)
                notes.append(
                    f"no {fallback_key} is named exactly {quoted(fallback_text, 80)}; "
                    "these are projects whose name or description mention it"
                )
                filters = fallback_filters

        pagination = _attr(results, "pagination") if results is not None else None
        total = _attr(pagination, "total")
        if total is None and results is not None:
            total = len(_attr(results, "results") or [])

        entries = tuple(
            entry_from_dto(dto)
            for dto in (_attr(results, "results") or [])[:_RESULT_LIMIT]
        )

        return ProjectSearchEvidence(
            status="OK",
            user_id=user_id,
            filters=tuple(sorted(filters.items())),
            total_matches=int(total) if total is not None else 0,
            projects=entries,
            order=_order_label(search),
            notes=tuple(notes),
        )
    except Exception:
        logger.exception(f"user {user_id} project search failed")
        return ProjectSearchEvidence(status="UNAVAILABLE", user_id=user_id)
