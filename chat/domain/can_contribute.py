"""Can the asker map or validate one project right now, and if not, why.

Uses TM's own permission checks (the ones the map and validate buttons rely
on), so the answer matches what the asker will see. They only read; the
evidence path's read-only wrapper and transaction would refuse a write.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional

from loguru import logger

from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase

CONTRIBUTE_OPERATION = "get_contribution_permissions"
CONTRIBUTE_PROVENANCE = "ProjectService.is_user_permitted_to_map / _to_validate"

# MappingNotAllowed / ValidatingNotAllowed, in the words of a TM user.
_REASONS = {
    "USER_ALREADY_HAS_TASK_LOCKED": "you already have a task locked; finish or release it first",
    "USER_NOT_CORRECT_MAPPING_LEVEL": "your mapping level is below the level this project requires",
    "USER_NOT_ACCEPTED_LICENSE": "you have not accepted this project's imagery license yet",
    "USER_NOT_ON_ALLOWED_LIST": "this project is limited to selected users or teams, and you are not one of them (or your account is blocked)",
    "PROJECT_NOT_PUBLISHED": "the project is not published yet",
    "USER_NOT_TEAM_MEMBER": "only members of the project's teams can do this",
    "PROJECT_HAS_NO_TEAM": "the project requires a team but has none assigned",
    "NOT_A_MAPPING_TEAM": "your team on this project is not allowed to map",
    "NOT_A_VALIDATION_TEAM": "your team on this project is not allowed to validate",
    "USER_NOT_VALIDATOR": "you do not have validator rights on this project",
}


def _reason(raw: Any) -> Optional[str]:
    name = getattr(raw, "name", None) or (str(raw) if raw else "")
    if not name:
        return None
    return _REASONS.get(name, name.replace("_", " ").lower())


@dataclass(frozen=True)
class ContributionPermissionsEvidence(EvidenceBase):
    """Whether the asker can map and validate one project now."""

    status: DomainStatus
    project_id: int
    operation: str = CONTRIBUTE_OPERATION
    can_map: Optional[bool] = None
    map_reason: Optional[str] = None
    can_validate: Optional[bool] = None
    validate_reason: Optional[str] = None
    provenance: str = CONTRIBUTE_PROVENANCE

    _CITATION_KIND = "permissions"
    _CITATION_TITLE = "Project {id} contribution permissions"
    _CITATION_HEADING = "can_i_contribute"
    _CITATION_SOURCE = {
        "path": "backend/services/project_service.py",
        "symbol": "ProjectService.is_user_permitted_to_map",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    @staticmethod
    def _line(label: str, allowed: Optional[bool], reason: Optional[str]) -> str:
        if allowed is None:
            return f"{label}: could not be checked right now"
        if allowed:
            return f"{label}: yes"
        return f"{label}: no — {reason or 'not allowed'}"

    def _body_lines(self) -> List[str]:
        return [
            self._line("you_can_map_this_project_now", self.can_map, self.map_reason),
            self._line(
                "you_can_validate_this_project_now",
                self.can_validate,
                self.validate_reason,
            ),
        ]


async def get_contribution_permissions_evidence(
    user_id: int, project_id: int, db: Any
) -> ContributionPermissionsEvidence:
    """Authorized read-only map/validate permission check for the asker."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ContributionPermissionsEvidence(status=status, project_id=project_id)

    from backend.services.project_service import ProjectService

    results = {}
    for key, check in (
        ("map", ProjectService.is_user_permitted_to_map),
        ("validate", ProjectService.is_user_permitted_to_validate),
    ):
        try:
            allowed, reason = await check(project_id, user_id, db)
            results[key] = (bool(allowed), None if allowed else _reason(reason))
        except Exception:
            logger.exception(f"project {project_id} {key} permission check failed")
            results[key] = (None, None)

    if all(value[0] is None for value in results.values()):
        return ContributionPermissionsEvidence(
            status="UNAVAILABLE", project_id=project_id
        )
    return ContributionPermissionsEvidence(
        status="OK",
        project_id=project_id,
        can_map=results["map"][0],
        map_reason=results["map"][1],
        can_validate=results["validate"][0],
        validate_reason=results["validate"][1],
    )
