---
id: KB-ADM-01
title: Organizations
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- states
- restrictions
inventory_rows:
- INV-081
- INV-082
- INV-083
- INV-084
sources:
- backend: backend/services/organisation_service.py
- backend: backend/models/postgis/organisation.py
- frontend: frontend/src/views/organisationDetail.js
- frontend: frontend/src/views/organisationManagement.js
- guide: retrieval/sources/learnosm-tm-admin.json
---

# Organizations

## What organizations are

Organizations are the ownership umbrella for projects and teams. An organization may represent a humanitarian program, a mapping community, or any OpenStreetMap group. Each project belongs to one organization. Campaigns can group organizations and projects together.

## Viewing an organization

The organization page shows name, slug, logo, description, website, type, subscription information where shown, managers, and teams. You can view an organization as a guest — no login is required.

Team visibility is filtered: organization managers see all teams; other viewers see only public teams.

### Types

Organizations have a type such as Free, Discounted, or Full Fee that reflects their subscription arrangement.

## Creating, updating, and deleting

- **Who can create:** Only administrators can create organizations.
- **Who can update:** Organization managers and administrators can update their organization.
- **Who can delete:** Only administrators can delete, and only when the organization has no projects. If projects exist, deletion is blocked.
- **Name uniqueness:** Organization names must be unique. Attempting to create a duplicate returns a name-exists error.

## Managing organization managers

Each organization has at least one manager.

- Administrators and existing organization managers can manage the manager list.
- Removing the last manager is blocked with a message that at least one manager is required.
- A non-manager cannot manage membership.

## Organization and campaign membership

Organizations can be linked to campaigns and vice versa. Duplicate assignments are rejected. This grouping helps filter discovery and show related projects.

## Troubleshooting

- **OrgHasProjects (delete blocked):** Remove or reassign projects before deleting the organization.
- **MustHaveAdmin:** You cannot remove the final manager.

## See also

- [Teams](../../administrator/02-teams.md)
- [System configuration, i18n, and APIs](../../administrator/04-system-configuration.md)
- [Project permissions and teams](../../project-manager/03-permissions-and-teams.md)

## Sources

- Organization service and model, organization detail and management views, and LearnOSM administration guide.
