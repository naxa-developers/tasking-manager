---
id: KB-VAL-01
title: Validating tasks
status: published
priority: P0
authoritative: false
topics:
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- states
- state-transitions
- restrictions
- troubleshooting
inventory_rows:
- INV-037
- INV-038
- INV-039
- INV-040
sources:
- guide: retrieval/sources/learnosm-validation.json
- guide: retrieval/sources/learnosm-tm-user.json
- documentation: docs/validation.md
- wiki: retrieval/sources/osm-wiki-quality-assurance.json
- backend: backend/services/validator_service.py
- backend: backend/services/project_service.py
- backend: backend/models/postgis/statuses.py
---

# Validating tasks

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Prerequisites

- You are logged in and permitted to validate on that project. Validation often requires a higher mapper level than mapping (commonly Intermediate), license acceptance if the project requires it, and team membership if validation is team-restricted. See [Roles and permissions — overview](../general/05-roles-and-permissions-overview.md).
- The task is in a state that can be validated: Mapped, Bad imagery, or Invalidated.
- You have no other task currently locked. Mapping and validation share a single lock budget — holding a task for mapping blocks locking another for validation and vice-versa.

For the meaning of each state, see [Task states and lifecycle](../general/03-task-states-and-lifecycle.md).

## 1. Lock tasks for validation

Select one or more tasks that are Mapped, Bad imagery, or Invalidated and choose Lock for validation.

## 2. Review and then unlock

- **Mark as validated** — The mapping is satisfactory.
- **Mark as invalidated** — The mapping has issues that need fixing. Include a comment explaining what to correct and, where the interface offers it, choose mapping-issue categories with counts.
- **Stop validating** — Release the lock without marking, returning the task to its prior state (for example Mapped).

You can add a comment when unlocking. If you validated or invalidated, the original mapper is notified unless you are notifying yourself.

## Who can validate and who cannot

- **Who can:** Validators who satisfy the project's level, license, team (Validators or Project Managers), and private/draft visibility checks, and who are not already holding another lock, and who did not do the original mapping. Only administrators may validate their own mapped tasks — project managers, organization managers, and other validators cannot.
- **Who cannot:** Guests; blocked users; users below the required level; users not in a required validator team; users not on the allowed list for a private project; users who already have a task locked; users trying to validate a task they mapped. Only administrators may validate their own mapped task — project managers and other validators receive `CannotValidateMappedTask` (403) when attempting to self-validate. Validators also cannot lock tasks that are not Mapped, Bad imagery, or Invalidated.

Failures return distinct SubCodes such as `CannotValidateMappedTask` (self-validation), `NotReadyForValidation`, or `UserAlreadyHasTaskLocked`. See [Error codes and troubleshooting](../general/13-error-codes-and-troubleshooting.md).

## Self-validation guard

The Tasking Manager prevents you from validating a task you mapped yourself. The reason shown is that tasks cannot be validated by the same user who marked the task as mapped or bad imagery. The check compares the mapped-by user to the validator; only administrators bypass it — this is separate from the broader project-manager permission that lets managers validate *other* users' tasks. Project managers, organization managers, and other validators cannot self-validate and will receive `CannotValidateMappedTask`.

## After validation

The mapper is notified of the result. Invalidated tasks return to the mapping queue and can be remapped. Validated tasks contribute to validated progress on the project.

## See also

- [Task states and lifecycle](../general/03-task-states-and-lifecycle.md)
- [Mapping issues and invalidation history](./02-mapping-issues-and-invalidation-history.md)
- [Roles and permissions — overview](../general/05-roles-and-permissions-overview.md)
- [Tagging, presets, and quality assurance](./03-quality-assurance-and-tagging.md)

## Sources

- Validation guide, LearnOSM validation and tasking guides, validator and project services, and status definitions.
