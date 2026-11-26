---
id: KB-GEN-13
title: Error codes and troubleshooting (authoritative error surface)
status: published
priority: P0
authoritative: true
topics:
- troubleshooting
- restrictions
- role-capability-permissions
inventory_rows:
- INV-131
- INV-132
- INV-133
- INV-134
sources:
- documentation: docs/developers/error_code.md
- backend: backend/error_messages.json
- backend: backend/exceptions.py
- frontend: frontend/src/components/taskSelection/permissionErrorModal.js
- guide: retrieval/sources/learnosm-id-editor.json
---

# Error codes and troubleshooting (authoritative)

This is the authoritative reference for errors. Other guides link to the relevant anchor here instead of repeating the catalog.

## How errors are reported

The application returns HTTP status codes with a JSON body containing a stable `SubCode` and a human message. The message text may change, but the SubCode stays the same.

- **400 Bad request** — InvalidData, MustBeFeatureCollection, InvalidMultipolygon, PropertyNotFound, BBoxTooBigError, SelfIntersectingAOI, etc.
- **401 Unauthorized** — InvalidToken, ExpiredToken, BadSignature, UnableToAuth, UserNotTeamManager, LoginToFilterManager.
- **403 Forbidden** — InvalidTaskState, LockBeforeUnlocking, TaskNotOwned, UserAlreadyHasTaskLocked, UserNotAllowed, ProjectNotPublished, PrivateProject, ProjectNotFetched, NotPermittedToCreate, UserPermissionError, OnlyAdminAccess, NeedAdminRole, DeletePermissionError, HasMappedTasks, CannotValidateMappedTask, NotReadyForValidation, NotLockedForValidation, UndoPermissionError, LockToSplit, SmallToSplit, SplitGeoJsonError, SelfIntersectingAOI, etc.
- **404 Not found** — ProjectNotFound, TaskNotFound, TeamNotFound, UserNotFound, and other resource not-found codes.
- **409 Conflict** — UserLicenseError, NameExists.

See `docs/developers/error_code.md` for the full table.

## I cannot lock a task for mapping

- **`UserAlreadyHasTaskLocked` (403)** — You already have a task locked elsewhere. Finish or release that lock first. See [Comments, task history, and managing your lock](../../mapper/05-comments-history-and-lock-management.md).
- **`InvalidTaskState` (403)** — The task is not in a mappable state. Only tasks that are Ready or Invalidated can be locked for mapping. See [Task states and lifecycle](./03-task-states-and-lifecycle.md).
- **`ProjectNotPublished` (403)** — The project is still a draft. Only the author, organization managers, or assigned team managers can view drafts.
- **`PrivateProject` (403)** — You do not have permission to view this private project. See [Private projects and access control](./06-private-projects-and-access-control.md).
- **`UserLicenseError` (409)** — You must accept the project's data license first.
- **`UserNotCorrectMappingLevel` / permission errors** — Your mapper level or team membership does not satisfy the project's requirements. See [Roles and permissions — overview](./05-roles-and-permissions-overview.md).

## Common troubleshooting

### I cannot lock a task for validation

- **`CannotValidateMappedTask` (403)** — You cannot validate a task you mapped yourself. Only administrators may validate their own tasks — project managers, organization managers, and other validators receive this error when they try. See [Validating tasks](../../validator/01-validation-workflow.md#self-validation-guard).
- **`NotReadyForValidation` (403)** — The task must be Mapped, marked Bad imagery, or Invalidated before it can be locked for validation.
- **`UserAlreadyHasTaskLocked` (403)** — You already hold a lock; release it before validating another task.

### I cannot unlock or submit

- **`TaskNotOwned` / `LockBeforeUnlocking` (403)** — You are trying to unlock a task you do not hold, or that is not in the locked state you hold. Only the lock holder can submit.
- **`NotLockedForValidation` (403)** — The task is not locked for validation by you.

### I cannot split a task

- **`LockToSplit` (403)** — The task must be locked for mapping by you.
- **`SmallToSplit` (403)** — The task is already too small.
- **`SplitOtherUserTask` (403)** — You are trying to split a task held by someone else.
- **`SplitGeoJsonError` (403)** — The generated split geometry is invalid.

### Imagery issues

If imagery fails to load or presets are missing, the editor falls back silently: the background may switch to a default imagery source, custom imagery offset is reset, or preset filters are cleared. Check the imagery settings on the task. This is a fallback, not a hard error.

### My lock disappeared

> **Needs verification — M-01:** Your lock can be released automatically if you do not submit in time. The system releases stale locks both when the project is next fetched and by a background job. The exact lock duration and background interval are configuration-dependent and have not been verified for this instance.

### Support channels

Use the project's Questions and Comments thread to contact the project manager, and check the Learn pages for video tutorials. Guests cannot post comments.

## See also

- [Roles and permissions — overview](./05-roles-and-permissions-overview.md)
- [Task states and lifecycle](./03-task-states-and-lifecycle.md)

### Sources

- Error code documentation, error messages, exceptions, and permission error modals.
