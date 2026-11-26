from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, List, Optional

from aiocache import SimpleMemoryCache
from loguru import logger
from starlette.concurrency import run_in_threadpool

from chat.domain._rows import _attr
from chat.domain.evidence import DomainStatus, EvidenceBase, safe_value

OSM_OPERATION = "get_user_osm_stats"
OSM_PROVENANCE = "UserService.get_osm_details_for_user"


@dataclass(frozen=True)
class UserOsmStatsEvidence(EvidenceBase):
    """The asker's OpenStreetMap account details."""

    status: DomainStatus
    user_id: int
    operation: str = OSM_OPERATION
    osm_username: Optional[str] = None
    account_created: Optional[str] = None
    changeset_count: Optional[int] = None
    provenance: str = OSM_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "osm"
    _CITATION_TITLE = "User {id} OpenStreetMap stats"
    _CITATION_HEADING = "user_osm_stats"
    _CITATION_SOURCE = {
        "path": "backend/services/users/user_service.py",
        "symbol": "UserService.get_osm_details_for_user",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.osm_username:
            lines.append(f"osm_username: {safe_value(self.osm_username, 64)}")
        if self.account_created:
            lines.append(f"osm_account_created: {safe_value(self.account_created, 32)}")
            age = _age_days(self.account_created)
            if age is not None:
                lines.append(f"osm_account_age_days: {age}")
        if self.changeset_count is not None:
            lines.append(f"osm_changeset_count: {self.changeset_count}")
        return lines


def _age_days(created: str) -> Optional[int]:
    try:
        when = datetime.datetime.fromisoformat(str(created).replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - when).days


# Live OSM API call: shorter than the op budget so the worker thread never
# outlives the turn, and cached per user (account data changes slowly).
_OSM_TIMEOUT_SECONDS = 4.0
_CACHE_TTL_SECONDS = 3600.0
_CACHE = SimpleMemoryCache(namespace="rag_osm_user")


async def _osm_details(user_id: int) -> Any:
    key = f"osm:{user_id}"
    cached = await _CACHE.get(key)
    if cached is not None:
        return cached
    from backend.services.users.osm_service import OSMService

    dto = await run_in_threadpool(
        OSMService.get_osm_details_for_user, user_id, _OSM_TIMEOUT_SECONDS
    )
    await _CACHE.set(key, dto, ttl=_CACHE_TTL_SECONDS)
    return dto


async def get_user_osm_stats_evidence(user_id: int, db: Any) -> UserOsmStatsEvidence:
    """Read-only OSM account details for the asker (one GET to the OSM API)."""
    from backend.models.postgis.user import User as UserModel

    user = await UserModel.get_by_id(user_id, db)
    username = _attr(user, "username")
    if not username:
        return UserOsmStatsEvidence(status="NOT_FOUND", user_id=user_id)

    try:
        dto = await _osm_details(user_id)
    except Exception:
        logger.exception(f"user {user_id} OSM details fetch failed")
        return UserOsmStatsEvidence(status="UNAVAILABLE", user_id=user_id)

    return UserOsmStatsEvidence(
        status="OK",
        user_id=user_id,
        osm_username=str(username),
        account_created=_attr(dto, "account_created"),
        changeset_count=_attr(dto, "changeset_count"),
    )
