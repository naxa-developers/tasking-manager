---
id: KB-GEN-05
title: Roles and permissions — overview and reference (authoritative)
status: published
priority: P0
authoritative: true
topics:
- what-is
- role-capability-permissions
- negative-permissions
- preconditions
- restrictions
- troubleshooting
inventory_rows:
- INV-075
- INV-076
- INV-077
- INV-078
- INV-079
sources:
- backend: backend/models/postgis/statuses.py
- backend: backend/services/project_service.py
- backend: backend/services/project_admin_service.py
- backend: backend/services/team_service.py
- frontend: frontend/src/components/projectDetail/permissionBox.js
- guide: retrieval/sources/learnosm-tm-admin.json
- documentation: docs/developers/error_code.md
---

# Roles and permissions — overview and reference (authoritative)

This is the authoritative reference for who can do what. Workflow guides summarize only the permissions relevant to that workflow and link back here for the full tables.

## Roles

- **Guest (not logged in)** — Can browse public, published projects and view organization and user profiles. Cannot lock tasks, comment, or edit.
- **Mapper** — Logged-in user who can map when permitted. All authenticated users start as mappers unless otherwise assigned.
- **Validator** — Experienced mapper permitted to review mapped tasks. Validators are mappers with additional validation permission on a project.
- **Project manager** — Member of a project team with manager role for that project, or the project author. Can edit and manage the project.
- **Organization manager** — Manages an organization and can create projects under it.
- **Team manager** — Manages a team and its membership.
- **Administrator** — Can manage organizations, teams, users, licenses, and system configuration. Administrators and project managers bypass some project restrictions.

A single user can hold several of these at once (for example, organization manager and validator).

## Who can view a project

- **Public + published** → anyone, including guests.
- **Private + published** → only the project author, users on the allowed list, members of assigned teams, organization managers for that organization, and administrators.
- **Draft** → only the author, organization managers, assigned team managers, and administrators. Regular mappers cannot view drafts at all.

Requests without permission receive a 403 error. See [Private projects and access control](./06-private-projects-and-access-control.md) for the full matrix.

## Who can map

A mapper can lock a task for mapping when **all** of these are true:

1. They are not blocked and are logged in.
2. The project is published.
3. They have no other task currently locked (mapping and validation share a single lock budget — see [One-lock rule](./03-task-states-and-lifecycle.md#one-lock-rule)).
4. Any required data license for the project has been accepted.
5. Their mapper level meets the project's minimum mapping level, if one is set.
6. If the project restricts mapping to teams, they belong to a team assigned as Mappers (or Validators or Project Managers) for that project.
7. If the project is private, they are on the allowed list or in an assigned team, or they are an organization manager or administrator.

Who cannot: guests cannot map; blocked users cannot map; users who have not accepted a required license cannot map; users below the required level cannot map; users not in a required team cannot map; users not on the allowed list for a private project cannot map; users who already have a task locked cannot lock another. Each failure returns a distinct error such as `UserNotAllowed`, `ProjectNotPublished`, `UserAlreadyHasTaskLocked`, or `UserNotAcceptedLicense`. If the task is not in a mappable state (for example it is already validated), the error is `InvalidTaskState`.

## Who can validate

Validation follows a similar decision but checks validation-specific gates:

1. The mapper is not blocked and is logged in.
2. The project is published.
3. They have no other task locked (mapping and validation share a single lock budget — see [One-lock rule](./03-task-states-and-lifecycle.md#one-lock-rule)).
4. Required license accepted.
5. Their mapper level meets the project's minimum validation level (often Intermediate by default).
6. If validation is restricted to teams, they belong to a team assigned as Validators or Project Managers for that project. A team assigned only as Mappers is not sufficient.
7. Private project allowed-list/team check as above.

Additionally, validators **cannot validate their own mapping** unless they are an administrator — only administrators may validate their own tasks. Project managers, organization managers, and other validators cannot self-validate, even though they can validate tasks mapped by other users. Attempting to self-validate without administrator permission returns `CannotValidateMappedTask`. The distinction is: being able to *validate tasks* on a project (level/team/license) does not grant the ability to validate *your own* task. The task must be in Mapped, Bad imagery, or Invalidated to be locked for validation; otherwise the error is `NotReadyForValidation`.

## Teams and levels

- **Team-gated (TEAMS)** means the project manager assigned at least one team to the relevant role. If the project says mapping is team-restricted but no mapper team is assigned, the project cannot be saved.
- **Level-gated** compares your mapper level ordering to the project's required level. Being below the threshold blocks lock with `UserNotCorrectMappingLevel`. Levels are described in [Mapper levels and badges](./07-mapper-levels-and-badges.md).

## Organization and project-manager bypass

Project author, organization managers, assigned team managers with the Project Manager role for that project, and administrators are treated as managers for that project and bypass team, level, and private-list checks when viewing or managing the project.

## What happens if you try

All permission failures return a JSON error with a stable `SubCode` and a 403 or 409 status. See [Error codes and troubleshooting](./13-error-codes-and-troubleshooting.md) to translate a SubCode into what went wrong and what to do next.

## See also

- [Private projects and access control](./06-private-projects-and-access-control.md)
- [Mapper levels and badges](./07-mapper-levels-and-badges.md)
- [Project permissions and teams](../../project-manager/03-permissions-and-teams.md)

## Sources

- User, team, organization, and project services; permission checks; LearnOSM administration guide; error code documentation.
