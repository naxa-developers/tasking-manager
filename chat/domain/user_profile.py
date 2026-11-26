from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _names
from chat.domain.evidence import DomainStatus, EvidenceBase, safe_value

PROFILE_OPERATION = "get_user_profile"
PROFILE_PROVENANCE = (
    "UserService.get_mapping_level + mapping badges of the next level + user_stats"
)

_MAX_BADGES = 12

_USER_STATS_QUERY = (
    "SELECT stats, date_obtained FROM user_stats WHERE user_id = :user_id"
)
_LEVEL_QUERY = """
    SELECT ml.id, ml.name, ml.ordering
    FROM users u
    JOIN mapping_levels ml ON ml.id = u.mapping_level
    WHERE u.id = :user_id
"""


@dataclass(frozen=True)
class Requirement:
    badge: str
    metric: str
    have: int
    need: int


def _json(value: Any) -> Dict[str, Any]:
    """JSON columns come back as str from raw queries, parsed from Core ones."""
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _number(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


@dataclass(frozen=True)
class UserProfileEvidence(EvidenceBase):
    """Mapping level and progress towards the next level, for the asker only."""

    status: DomainStatus
    user_id: int
    operation: str = PROFILE_OPERATION
    current_level: Optional[str] = None
    next_level: Optional[str] = None
    max_level: bool = False
    requirements: Tuple[Requirement, ...] = ()
    stats_as_of: Optional[str] = None
    earned_badges: Tuple[str, ...] = ()
    missing_badges: Tuple[str, ...] = ()
    provenance: str = PROFILE_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "profile"
    _CITATION_TITLE = "User mapping profile"
    _CITATION_HEADING = "user_profile"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/mapping_badge.py",
        "symbol": "MappingBadge.get_related_to_level",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.current_level:
            lines.append(f"current_mapping_level: {safe_value(self.current_level, 64)}")
        if self.max_level:
            lines.append("next_level: none — the user is at the highest mapping level")
        elif self.next_level:
            lines.append(f"next_level: {safe_value(self.next_level, 64)}")
            if self.requirements:
                # Each requirement counts only up to its own target: going far
                # past one does not make up for falling short on another.
                have = sum(min(r.have, r.need) for r in self.requirements)
                need = sum(r.need for r in self.requirements)
                when = (
                    f" (your stats as of {self.stats_as_of})"
                    if self.stats_as_of
                    else ""
                )
                lines.append(f"progress_towards_next_level: {have} / {need}{when}")
                for r in self.requirements:
                    done = (
                        " — done" if r.have >= r.need else f" — {r.need - r.have} to go"
                    )
                    lines.append(
                        f"- badge {safe_value(r.badge, 64)}: {safe_value(r.metric, 40)} "
                        f"{r.have} / {r.need}{done}"
                    )
        if self.earned_badges:
            badges = ", ".join(
                safe_value(b, 64) for b in self.earned_badges[:_MAX_BADGES]
            )
            shown = min(len(self.earned_badges), _MAX_BADGES)
            label = f"earned_badges ({len(self.earned_badges)}"
            label += f", showing {shown})" if len(self.earned_badges) > shown else ")"
            lines.append(f"{label}: {badges}")
        else:
            lines.append("earned_badges: none — no badges earned yet")
        if self.missing_badges:
            missing = ", ".join(
                safe_value(b, 64) for b in self.missing_badges[:_MAX_BADGES]
            )
            lines.append(f"badges_still_needed_for_next_level: {missing}")
        return lines


async def get_user_profile_evidence(user_id: int, db: Any) -> UserProfileEvidence:
    """Read-only mapping level and badge progress for the authenticated user."""
    try:
        from backend.models.postgis.mapping_badge import MappingBadge
        from backend.models.postgis.mapping_level import MappingLevel

        level = await db.fetch_one(query=_LEVEL_QUERY, values={"user_id": user_id})
        if level is None:
            return UserProfileEvidence(status="NOT_FOUND", user_id=user_id)
        current_level = _attr(level, "name")

        earned_rows = await MappingBadge.get_public_for_user(user_id, db)
        # Count every earned badge; only the rendered list is capped.
        earned_badges = _names(earned_rows)

        earned_ids = set()
        try:
            all_rows = await MappingBadge.get_related_to_user(user_id, db)
            earned_ids = {
                int(_attr(row, "id"))
                for row in all_rows or []
                if _attr(row, "id") is not None
            }
        except Exception:
            logger.exception(f"user {user_id} badge id lookup failed")

        next_row = None
        ordering = _attr(level, "ordering")
        if ordering is not None:
            next_row = await MappingLevel.get_next(ordering, db)
        if next_row is None:
            return UserProfileEvidence(
                status="OK",
                user_id=user_id,
                current_level=current_level,
                max_level=True,
                earned_badges=earned_badges,
            )
        next_name = _attr(next_row, "name")

        required = await MappingBadge.get_related_to_level(_attr(next_row, "id"), db)
        badges = [
            badge
            for badge in required or []
            if _attr(badge, "name")
            and _attr(badge, "is_enabled") is not False
            and not _attr(badge, "is_internal")
        ]
        missing_badges = tuple(
            str(_attr(badge, "name"))
            for badge in badges
            if _attr(badge, "id") not in earned_ids
        )

        stats_row = await db.fetch_one(
            query=_USER_STATS_QUERY, values={"user_id": user_id}
        )
        stats = _json(_attr(stats_row, "stats"))
        obtained = _attr(stats_row, "date_obtained")
        requirements = tuple(
            Requirement(
                badge=str(_attr(badge, "name")),
                metric=str(metric),
                have=_number(stats.get(metric)),
                need=_number(target),
            )
            for badge in badges
            for metric, target in _json(_attr(badge, "requirements")).items()
            if _number(target) > 0
        )

        return UserProfileEvidence(
            status="OK",
            user_id=user_id,
            current_level=current_level,
            next_level=str(next_name) if next_name else None,
            requirements=requirements,
            stats_as_of=(
                obtained.strftime("%Y-%m-%d") if hasattr(obtained, "strftime") else None
            ),
            earned_badges=earned_badges,
            missing_badges=missing_badges,
        )
    except Exception:
        logger.exception(f"user {user_id} profile fetch failed")
        return UserProfileEvidence(status="UNAVAILABLE", user_id=user_id)
