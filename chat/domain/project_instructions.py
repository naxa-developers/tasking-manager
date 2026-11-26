"""How to contribute to one project: its own instructions and settings.

"How do I map this project?" is answered by the project manager's
instructions, not by the general knowledge base.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none
from chat.domain.active_projects import MAPPING_TYPE_NAMES
from chat.domain.auth import authorize_project
from chat.domain.evidence import DomainStatus, EvidenceBase, safe_block, safe_value

INSTRUCTIONS_OPERATION = "get_project_instructions"
INSTRUCTIONS_PROVENANCE = "project_info.instructions + project settings"

_MAX_INSTRUCTIONS_CHARS = 1500
_MAX_PER_TASK_CHARS = 400

_EDITORS = {
    0: "iD",
    1: "JOSM",
    2: "Potlatch 2",
    3: "Field Papers",
    4: "custom editor",
    5: "Rapid",
}
_DIFFICULTY = {1: "easy", 2: "moderate", 3: "challenging"}
# MappingPermission / ValidationPermission: who, on top of the level rule.
_PERMISSION = {0: "anyone", 2: "only members of the project's teams"}

_QUERY = """
    SELECT p.mapping_types, p.imagery, p.mapping_editors, p.validation_editors,
           p.enforce_random_task_selection, p.difficulty, p.mapping_permission,
           p.validation_permission, p.license_id,
           map_level.name AS mapping_level_required,
           validate_level.name AS validation_level_required,
           COALESCE(pi_locale.instructions, pi_default.instructions) AS instructions,
           COALESCE(pi_locale.per_task_instructions, pi_default.per_task_instructions)
               AS per_task_instructions
    FROM projects p
    LEFT JOIN project_info pi_locale
        ON pi_locale.project_id = p.id AND pi_locale.locale = 'en'
    LEFT JOIN project_info pi_default
        ON pi_default.project_id = p.id AND pi_default.locale = p.default_locale
    LEFT JOIN mapping_levels map_level ON map_level.id = p.mapping_permission_level_id
    LEFT JOIN mapping_levels validate_level
        ON validate_level.id = p.validation_permission_level_id
    WHERE p.id = :project_id
"""


def _who(permission: Any, level: Any) -> Optional[str]:
    who = _PERMISSION.get(_int_or_none(permission))
    if who is None:
        return None
    if level:
        return f"{who}, at mapping level {safe_value(level, 32)} or above"
    return who


def _names(values: Any, table: dict) -> Tuple[str, ...]:
    return tuple(table.get(_int_or_none(v), str(v)) for v in (values or []))


def _imagery(raw: Any) -> Optional[str]:
    """TM stores either a named layer (Bing, EsriWorldImagery, ...) or a TMS URL."""
    text = str(raw or "").strip()
    if not text:
        return None
    if re.match(r"^(tms|wms|wmts)\[?", text, re.I) or text.startswith("http"):
        return f"custom imagery layer ({safe_value(text, 160)})"
    return safe_value(text, 80)


@dataclass(frozen=True)
class ProjectInstructionsEvidence(EvidenceBase):
    """One project's instructions and the settings that shape how to map it."""

    status: DomainStatus
    project_id: int
    operation: str = INSTRUCTIONS_OPERATION
    instructions: Optional[str] = None
    per_task_instructions: Optional[str] = None
    what_to_map: Tuple[str, ...] = ()
    imagery: Optional[str] = None
    mapping_editors: Tuple[str, ...] = ()
    validation_editors: Tuple[str, ...] = ()
    random_task_selection: Optional[bool] = None
    difficulty: Optional[str] = None
    who_can_map: Optional[str] = None
    who_can_validate: Optional[str] = None
    license_required: bool = False
    provenance: str = INSTRUCTIONS_PROVENANCE

    _CITATION_KIND = "instructions"
    _CITATION_TITLE = "Project {id} instructions"
    _CITATION_HEADING = "project_instructions"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/project_info.py",
        "symbol": "ProjectInfo.instructions",
    }

    def _scope_id(self) -> Any:
        return self.project_id

    def _body_lines(self) -> List[str]:
        lines: List[str] = []
        if self.what_to_map:
            lines.append(f"what_to_map: {', '.join(self.what_to_map)}")
        if self.difficulty:
            lines.append(f"difficulty: {self.difficulty}")
        if self.imagery:
            lines.append(f"imagery: {self.imagery}")
        if self.mapping_editors:
            lines.append(f"editors_for_mapping: {', '.join(self.mapping_editors)}")
        if self.validation_editors:
            lines.append(
                f"editors_for_validation: {', '.join(self.validation_editors)}"
            )
        if self.random_task_selection is not None:
            lines.append(
                "task_selection: "
                + (
                    "TM picks a task for you (random selection is enforced)"
                    if self.random_task_selection
                    else "you choose your own task"
                )
            )
        if self.who_can_map:
            lines.append(f"who_can_map: {self.who_can_map}")
        if self.who_can_validate:
            lines.append(f"who_can_validate: {self.who_can_validate}")
        if self.license_required:
            lines.append(
                "imagery_license: you must accept the project's imagery license first"
            )
        if self.instructions:
            lines.append("project_instructions (written by the project manager):")
            lines.append(safe_block(self.instructions, _MAX_INSTRUCTIONS_CHARS))
        else:
            lines.append("project_instructions: none written for this project")
        if self.per_task_instructions:
            lines.append("per_task_instructions:")
            lines.append(safe_block(self.per_task_instructions, _MAX_PER_TASK_CHARS))
        return lines


async def get_project_instructions_evidence(
    user_id: int, project_id: int, db: Any
) -> ProjectInstructionsEvidence:
    """Authorized read-only instructions and contribution settings of one project."""
    status, _project = await authorize_project(user_id, project_id, db)
    if status != "OK":
        return ProjectInstructionsEvidence(status=status, project_id=project_id)

    try:
        row = await db.fetch_one(query=_QUERY, values={"project_id": project_id})
    except Exception:
        logger.exception(f"project {project_id} instructions fetch failed")
        return ProjectInstructionsEvidence(status="UNAVAILABLE", project_id=project_id)
    if row is None:
        return ProjectInstructionsEvidence(status="NOT_FOUND", project_id=project_id)

    random_selection = _attr(row, "enforce_random_task_selection")
    return ProjectInstructionsEvidence(
        status="OK",
        project_id=project_id,
        instructions=_attr(row, "instructions") or None,
        per_task_instructions=_attr(row, "per_task_instructions") or None,
        what_to_map=_names(_attr(row, "mapping_types"), MAPPING_TYPE_NAMES),
        imagery=_imagery(_attr(row, "imagery")),
        mapping_editors=_names(_attr(row, "mapping_editors"), _EDITORS),
        validation_editors=_names(_attr(row, "validation_editors"), _EDITORS),
        random_task_selection=(
            bool(random_selection) if random_selection is not None else None
        ),
        difficulty=_DIFFICULTY.get(_int_or_none(_attr(row, "difficulty"))),
        who_can_map=_who(
            _attr(row, "mapping_permission"), _attr(row, "mapping_level_required")
        ),
        who_can_validate=_who(
            _attr(row, "validation_permission"), _attr(row, "validation_level_required")
        ),
        license_required=_attr(row, "license_id") is not None,
    )
