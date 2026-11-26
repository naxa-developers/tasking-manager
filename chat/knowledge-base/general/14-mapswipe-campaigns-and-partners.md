---
id: KB-GEN-14
title: MapSwipe, campaigns, partners, and other project types
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- preconditions
- restrictions
inventory_rows:
- INV-135
- INV-136
- INV-137
- INV-138
- INV-139
sources:
- backend: backend/services/mapswipe_service.py
- backend: backend/services/campaign_service.py
- backend: backend/services/partner_service.py
- backend: backend/models/postgis/partner.py
- backend: backend/models/postgis/campaign.py
- frontend: frontend/src/views/partnersMapswipeStats.js
- frontend: frontend/src/views/campaigns.js
---

# MapSwipe, campaigns, partners, and other project types

## MapSwipe projects

Some projects use task geometries that were imported from an external source such as MapSwipe. These appear as arbitrary task polygons rather than a regular grid. Whether a project has MapSwipe-style tasks is determined when the project is created.

> **Needs verification — M-10:** MapSwipe tasks are created as arbitrary task geometries imported from an external source. Whether a task originated from MapSwipe is determined by how the project was created.

Tasking Manager retrieves MapSwipe statistics via a secured service when configured. MapSwipe project statistics include community contributions and user-group membership. Errors in that service are reported as MapSwipe network or GraphQL errors.

## Campaigns

A campaign groups several projects under a theme. Organizations and projects can be associated with campaigns. Campaigns appear as a filter when searching for projects and on project pages where assigned. Only administrators and project managers with the appropriate scope can create or link campaigns. A campaign cannot be assigned twice to the same organization or project.

## Partners

Partner pages highlight organizations that collaborate on mapping. Typical partner fields include name, hashtags, logo, permalink, and links. Partner management is an administrative feature; the set of fields that appear to regular mappers versus administrators may vary.

> **Needs verification — M-05:** Partner organizations and their visibility on the project or campaign pages depend on the deployment. Some partner fields are managed only by administrators.

## Sandbox and database variants

- **Sandbox** projects are isolated practice projects. They behave like regular projects but are clearly marked as sandbox.
- Most projects use the normal OpenStreetMap database. A small number of projects on specific deployments may target a separate database such as OpenHistoricalMap for historical mapping. The editor still saves edits through the configured OpenStreetMap connection.

## See also

- [Creating a new project](../../project-manager/01-creating-a-project.md)
- [System configuration, i18n, and APIs](../../administrator/04-system-configuration.md)
- [Finding work: project discovery and filtering](./08-search-and-discovery.md)

## Sources

- MapSwipe, campaign, and partner services and models, partner and MapSwipe statistics views, and campaigns view.
