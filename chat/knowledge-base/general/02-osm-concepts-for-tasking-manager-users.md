---
id: KB-GEN-02
title: OSM concepts needed to use the Tasking Manager
status: published
priority: P0
authoritative: false
topics:
- what-is
- osm-concepts
- configuration-concepts
inventory_rows:
- INV-157
sources:
- wiki: retrieval/sources/osm-wiki-map-features.json
- wiki: retrieval/sources/osm-wiki-changeset.json
- wiki: retrieval/sources/osm-wiki-osmcha.json
- guide: retrieval/sources/learnosm-beginner.json
- guide: retrieval/sources/learnosm-remote.json
- documentation: docs/validation.md
- frontend: frontend/src/components/taskSelection/changesetComment.js
---

# OSM concepts needed to use the Tasking Manager

## The OSM data model in one paragraph

OpenStreetMap represents real-world features as nodes, ways, and relations tagged with key=value pairs. When you map with the Tasking Manager you are adding those tags to the shared OSM database. Your edits become visible to all OSM users and data consumers after you save.

## Changesets and the project hashtag

Every save you make in your editor creates a **changeset**. The Tasking Manager configures each project with a **changeset comment** that includes a project hashtag like `#hotosm-project-1234`. Keep that hashtag in your changeset comment — it lets the community find the edits for a project and powers statistics that track contributions.

> **Good practice:** Copy the suggested comment from the project Instructions tab, add a short description of what you did, and include the source you used. Do not remove the hashtag.

## Tagging what the project asks for

Projects specify **mapping types** such as roads, buildings, waterways, or land use. Tagging guidance comes from the project's instructions and from the OSM Wiki Map Features. Common expectations:

- **Buildings** are traced as closed polygons and tagged as buildings.
- **Roads** are traced as lines with road classifications appropriate to the local context.
- **Waterways** include rivers and streams, following local imagery and ground knowledge.

If the project highlights private projects or restricted areas, only map what the instructions describe; do not add unrelated features.

## Imagery, sources, and attribution

Use the imagery the project suggests when it is available, or a sensible fallback. Record the source as the instructions request. High-resolution imagery makes it easier to identify buildings and roads; if the imagery is cloudy or unusable you can mark the task as having bad imagery rather than guessing.

## Quality checks and OSMCha

After mapping, experienced contributors review work. OSMCha is an external tool that lets validators inspect changesets filtered by hashtag or project. Projects may link an OSMCha filter to help quality assurance.

## See also

- [Task states and lifecycle](./03-task-states-and-lifecycle.md) — what happens to your task after you mark it mapped.
- [Tagging, presets, and quality assurance](../../validator/03-quality-assurance-and-tagging.md)

## Sources

- OSM Wiki Map Features, Changeset, Quality Assurance, HOT, and LearnOSM beginner/remote guides.
