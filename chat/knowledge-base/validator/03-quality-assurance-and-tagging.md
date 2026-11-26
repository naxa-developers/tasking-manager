---
id: KB-VAL-03
title: Tagging, presets, and quality assurance (OSMCha)
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- osm-concepts
- preconditions
- configuration-concepts
inventory_rows:
- INV-044
- INV-152
- INV-153
sources:
- wiki: retrieval/sources/osm-wiki-map-features.json
- wiki: retrieval/sources/osm-wiki-osmcha.json
- wiki: retrieval/sources/osm-wiki-quality-assurance.json
- guide: retrieval/sources/learnosm-tm-admin.json
- backend: backend/models/postgis/project.py
- frontend: frontend/src/components/projectDetail/osmchaButton.js
---

# Tagging, presets, and quality assurance (OSMCha)

## Tagging expectations

Each project's instructions describe what to map and how to tag it — for example, buildings as closed polygons, roads as lines, waterways, or land use. The tagging scheme follows the OSM Wiki Map Features. Using the expected tags makes data consistent for humanitarian and community use.

- **Project managers** choose which mapping types a project uses.
- **Mappers and validators** follow the per-task instructions and recommended presets.

## Presets

Projects may curate preset allow-lists for editors:

- **iD presets** — The set of feature templates offered in iD during mapping.
- **JOSM preset** — A preset file for JOSM.

Projects may also include a data license that you must accept before mapping or validating. If the preset configuration is malformed or absent, the editor falls back to the full set.

## OSMCha and quality assurance

**OSMCha** is an external tool for inspecting changesets, often filtered by the project's changeset hashtag. Project managers may configure an **OSMCha filter ID** for a project; a button on the project page then links validators directly to the relevant OSMCha view for that project.

Validators should also be aware of general QA expectations described in OSM Wiki Quality Assurance — for example, checking for overlapping buildings, duplicated roads, and appropriate tagging.

## See also

- [OSM concepts for Tasking Manager users](../../general/02-osm-concepts-for-tasking-manager-users.md)
- [Editors and imagery](../../mapper/04-editors-imagery-and-gpx.md)
- [Exporting data: HOT Export Tool, Overpass, and downloads](../../general/12-data-export-and-external-tools.md)

## Sources

- OSM Wiki Map Features, OSMCha, Quality Assurance, project model imagery and editor fields, and OSMCha button component.
