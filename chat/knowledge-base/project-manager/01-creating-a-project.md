---
id: KB-PM-01
title: Creating a new project
status: published
priority: P0
authoritative: false
topics:
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- states
- restrictions
- configuration-concepts
inventory_rows:
- INV-045
- INV-046
- INV-047
- INV-048
- INV-049
sources:
- guide: retrieval/sources/learnosm-tm-admin.json
- backend: backend/services/project_admin_service.py
- backend: backend/services/grid/grid_service.py
- backend: backend/services/campaign_service.py
- frontend: frontend/src/components/projectCreate/setAOI.js
- frontend: frontend/src/components/projectCreate/setTaskSizes.js
- frontend: frontend/src/components/projectCreate/trimProject.js
---

# Creating a new project

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Who can create

- **Who can:** Organization managers for the chosen organization and Tasking Manager administrators.
- **Who cannot:** Regular mappers, validators, or team members who are not organization managers cannot create projects.

Attempts by non-managers return a NotPermittedToCreate error.

## Step 1 — Define the area of interest (AOI)

You can define the AOI in two ways:

- **Draw on the map** — Use the drawing tools to trace a polygon tightly around the area you want mapped. Tightly framing the AOI reduces empty edge tasks.
- **Upload a file** — Import a GeoJSON, KML, or zipped shapefile containing the AOI or task geometries. You can also import pre-defined task polygons (for example a grid prepared in GIS or tasks from a MapSwipe import) by enabling the option to use uploaded polygons as tasks.

> **Needs verification — M-07:** File size limits for uploading an area of interest or task grid are not documented in the sources. Very large files may be rejected — try simplifying the geometry and splitting the area into smaller projects.

**Recommendations:** Keep a project under about 1,000 km² so it completes efficiently. The technical limit is around 5,000 km²; larger areas should be split into multiple projects.

## Step 2 — Define tasks

By default the area is divided into a regular grid. You can:

- **Resize tasks** — Use Larger and Smaller to adjust the overall size. Aim for a size that a confident mapper can finish in about 15 minutes, accounting for feature density (dense urban areas need smaller tasks than rural roads).
- **Selectively split** — Click to split specific tasks into four smaller pieces, or draw an area to split all tasks within it. The reset option clears custom splits.
- **Trim to the AOI** — Remove tasks that do not overlap the AOI, optionally clipping overlapping edge tasks exactly to the AOI outline. Very tiny clipped tasks below about 2,000 m² can be discarded.

Tasks can be split but not merged after creation.

## Step 3 — Assign organization and campaign

Choose the organization that will own the project and optionally link one or more campaigns that group related projects.

- **Who can assign:** The creator who is an organization manager for that organization.

## Step 4 — Changeset comment

Each project has a default changeset comment that includes a hashtag like `#hotosm-project-1234` plus any custom text you add. The system prefixes your custom text with the project's default hashtag when you save.

## Cloning

You can clone an existing project to reuse its area, tasks, and settings. The clone becomes a draft with you as author and must be published separately. You can optionally mark the clone as a sandbox project or target a different database.

## See also

- [Configuring a project](./02-configuring-a-project.md)
- [Project status and lifecycle](../../general/04-project-lifecycle-and-status.md)
- [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md)

## Sources

- LearnOSM administration guide, project administration and grid services, campaign service, and project creation components.
