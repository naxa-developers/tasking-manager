---
id: KB-PM-03
title: Project permissions and teams (authoritative applied view)
status: published
priority: P0
authoritative: true
topics:
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- states
- restrictions
- configuration-concepts
inventory_rows:
- INV-057
- INV-058
- INV-059
- INV-089
sources:
- guide: retrieval/sources/learnosm-tm-admin.json
- backend: backend/services/project_service.py
- backend: backend/services/team_service.py
- backend: backend/models/postgis/statuses.py
- frontend: frontend/src/components/projectEdit/teamSelect.js
- frontend: frontend/src/components/projectEdit/permissionsBlock.js
---

# Project permissions and teams (authoritative applied view)

This is the authoritative applied view for *how to configure* project permissions. The decision trees live in [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md); this page shows the knobs.

## The permission block

Projects expose a permission block with:

- **Mapping permission:** Anyone (ANY) or Only team members (TEAMS).
- **Validation permission:** Anyone or Only team members (with validator-specific team checks).
- **Minimum mapping/validation levels:** Beginner, Intermediate, Advanced.
- **Private flag** and **allowed users** list.
- **Team assignments** per role.

## Mapping and validation team restrictions

- When mapping permission is set to Teams, at least one team assigned to the project as Mappers (or also Validators/Project Managers) must exist; otherwise the project cannot be saved.
- When validation permission is set to Teams, at least one team assigned as Validators or Project Managers must exist. A team assigned only as Mappers does not satisfy validation.

The interface prevents saving with the reason `noTeamsAssigned` if the required team is missing.

## Levels

Each project sets a minimum mapping level and a separate minimum validation level. Mappers and validators must meet or exceed the relevant threshold. Level ordering is defined by the mapper level configuration.

See [Mapper levels and badges](../../general/07-mapper-levels-and-badges.md).

## Private and allowed users

When a project is private, you can list specific users who are explicitly allowed. That list is combined with assigned teams, the author, organization managers, and administrators to determine who can view the project. Being on the allowed list is not sufficient for mapping or validating if level or team requirements are not met.

See [Private projects and access control](../../general/06-private-projects-and-access-control.md).

## Team assignments

- You can link a team to the project as Mapper, Validator, Project Manager, or Read-only.
- A team can be linked multiple times with different roles, but the same team cannot be linked twice with the same role in the same project — the interface reports `duplicateTeamsAssigned` and blocks save.
- Removing a team-project link is allowed only when that link exists; otherwise a not-found error is returned.

## Editor whitelist and related toggles

Chosen editors for mapping and validation, custom editor details, and the `Enforce random task selection` toggle are part of the same configuration screen. At least one editor must be allowed for each of mapping and validation; selecting Custom without a URL blocks save.

## Who can configure

- **Who can:** Project author, organization managers for the owning organization, assigned team managers with the Project Manager role for that project, and administrators.
- **Who cannot:** Regular mappers, validators who are not managers for that project, and team members with only Mapper or Validator roles cannot edit configuration.

## See also

- [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md)
- [Private projects and access control](../../general/06-private-projects-and-access-control.md)
- [Mapper levels and badges](../../general/07-mapper-levels-and-badges.md)

## Sources

- LearnOSM administration guide, project and team services, status definitions, and permission and team selection components.
