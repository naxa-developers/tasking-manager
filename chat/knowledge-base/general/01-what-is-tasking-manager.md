---
id: KB-GEN-01
title: What the Tasking Manager is and how it fits the OSM ecosystem
status: published
priority: P0
authoritative: false
topics:
- what-is
- configuration-concepts
- osm-concepts
inventory_rows:
- INV-146
- INV-147
- INV-148
- INV-149
sources:
- documentation: docs/index.md
- documentation: docs/about.md
- guide: retrieval/sources/learnosm-tasking-manager.json
- wiki: retrieval/sources/osm-wiki-tasking-manager.json
- wiki: retrieval/sources/osm-wiki-hot.json
- frontend: frontend/src/views/learn.js
---

# What the Tasking Manager is and how it fits the OpenStreetMap ecosystem

## What it does

The Tasking Manager is a coordination tool for mapping in OpenStreetMap. A project manager defines an area of interest that needs mapping, the system divides it into smaller tasks, and teams of mappers and validators work through those tasks. The project page shows which areas still need mapping and which have been reviewed for quality.

It is free and open source software, originally built for the Humanitarian OpenStreetMap Team (HOT) and now used by many communities. Well-known deployments include the HOT Tasking Manager, TeachOSM, OpenStreetMap Indonesia, OpenStreetMap US, and others for OpenHistoricalMap and regional groups.

## How it fits the OSM ecosystem

- **OpenStreetMap** is the database of geographic information. Edits you make through the Tasking Manager are saved to OSM.
- **The Tasking Manager** is the coordinator — it tracks who is working on what and the state of each task.
- **Editors** such as iD, JOSM, and Rapid do the actual editing. They are launched from the Tasking Manager with the correct area and changeset comment.

## The high-level workflow

1. An administrator creates and publishes a mapping project for an area.
2. A mapper selects a task, locks it, completes the requested features, and marks it as mapped.
3. A validator reviews mapped tasks and marks them as validated or sends them back for more work.
4. Contributors and managers monitor progress on the project's statistics and activity.

See the [Learn section](../../general/01-what-is-tasking-manager.md) in the application for video tutorials and links to LearnOSM guides.

## Where to get help

- **Inside the Tasking Manager:** Use the Learn pages, project instructions, and the project's Questions and Comments thread to contact the project manager.
- **Outside:** Refer to LearnOSM coordination guides, OSM Wiki, and HOT working groups. Map features and tagging are explained in the [OSM concepts](./02-osm-concepts-for-tasking-manager-users.md) guide.

## See also

- [OSM concepts for Tasking Manager users](./02-osm-concepts-for-tasking-manager-users.md)
- [Finding work: project discovery and filtering](./08-search-and-discovery.md)

## Sources

- Official documentation, LearnOSM Tasking Manager overview, OSM Wiki Tasking Manager.
