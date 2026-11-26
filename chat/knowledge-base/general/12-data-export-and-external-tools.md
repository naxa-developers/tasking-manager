---
id: KB-GEN-12
title: 'Exporting data: HOT Export Tool, Overpass, and downloads'
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- preconditions
- restrictions
- osm-concepts
inventory_rows:
- INV-124
- INV-125
- INV-126
- INV-155
sources:
- backend: backend/services/overpass_service.py
- backend: backend/services/project_service.py
- backend: backend/services/license_service.py
- frontend: frontend/src/components/projectDetail/downloadOsmData.js
- frontend: frontend/src/components/projectDetail/downloadButtons.js
- wiki: retrieval/sources/osm-wiki-overpass-api.json
- guide: retrieval/sources/learnosm-tm-admin.json
---

# Exporting data: HOT Export Tool, Overpass, and downloads

## Downloading project areas and task grids

For any project you are permitted to view, you can download:

- **Area of interest (AOI)** — the overall boundary of the project as GeoJSON.
- **Task grid** — the task polygons as GeoJSON, either as a file or inline preview.

Use the Download buttons on the project page. Private and draft projects require permission, just like viewing the project page itself.

## Exporting mapped data

Mapped data can be exported for use outside the Tasking Manager:

- **HOT Export Tool** — Project managers configure which mapping types (roads, buildings, waterways, land use) are expected. Downloads are organized by project and mapping type, with separate files per geometry type (points, lines, polygons) and format (GeoJSON, shapefile, KML), stored under a project-specific path. You may be asked to wait briefly while the export prepares; on failure a message is shown and you can retry.
- **Overpass** — Advanced users can query OpenStreetMap data directly with the Overpass API using a polygon from the project geometry. Note: the shared public Overpass instance can be heavily loaded; keep query volume modest — community guidance treats fewer than 10,000 queries per day as safe — and set a descriptive User-Agent header when querying programmatically.

## Downloading task areas for your editor

You can download the geometry of one or more tasks as GPX or OSM XML to side-load into your editor or for offline use. These downloads are available from the task or project context where shown.

## Licenses

Some projects require you to accept a data license before you can map. If a license is required and you have not accepted it, mapping is blocked until you accept. This also governs the reuse of exported data from that project.

> **Needs verification — M-08:** The downloadable project list (CSV) includes core project attributes such as identifier, name, status, priority, difficulty, organization, and progress. The exact column set follows the deployed API and may vary slightly.

## See also

- [Reading the project page and selecting a task](../../mapper/02-project-page-and-task-selection.md)
- [Editors and imagery](../../mapper/04-editors-imagery-and-gpx.md)
- [OSM concepts for Tasking Manager users](./02-osm-concepts-for-tasking-manager-users.md)

## Sources

- Overpass service, project service, license service, download components, LearnOSM administration guide, and OSM Wiki Overpass API.
