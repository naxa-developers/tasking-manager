---
id: KB-PM-02
title: Configuring a project
status: published
priority: P0
authoritative: false
topics:
- how-to
- what-is
- preconditions
- states
- restrictions
- configuration-concepts
inventory_rows:
- INV-050
- INV-051
- INV-052
- INV-053
- INV-054
- INV-055
- INV-056
- INV-060
- INV-061
- INV-062
- INV-063
- INV-154
sources:
- guide: retrieval/sources/learnosm-tm-admin.json
- frontend: frontend/src/components/projectEdit/descriptionForm.js
- frontend: frontend/src/components/projectEdit/imageryForm.js
- frontend: frontend/src/components/projectEdit/metadataForm.js
- frontend: frontend/src/components/projectEdit/permissionsForm.js
- frontend: frontend/src/components/projectEdit/settingsForm.js
- frontend: frontend/src/components/projectEdit/priorityAreasForm.js
- backend: backend/models/postgis/project.py
---

# Configuring a project

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Overview

Configuration is done from the Project Edit view. Only the project author, organization managers for the owning organization, assigned team managers with the Project Manager role for that project, and administrators can edit.

- **Who can:** Managers for that project.
- **Who cannot:** Regular mappers or validators cannot edit. Attempts return a permission error.

## General information (per language)

Projects store information separately for each language:

- **Name, short description, description, instructions, and optional per-task instructions** — Required fields in the project's default language must all be provided before publishing, especially name, short description, description, and instructions.
- **Per-task instructions** — Optional additional guidance shown within a specific task.

If the default language information is incomplete, publishing fails.

## Status, priority, difficulty, and dates

- **Status:** Draft, Published, or Archived. See [Project status and lifecycle](../../general/04-project-lifecycle-and-status.md).
- **Priority:** Urgent, High, Medium, or Low.
- **Difficulty:** Easy, Moderate, or Challenging — helps mappers choose appropriate projects.
- **Due date:** Optional target date.

## License, campaign, and country

- **License:** If a data license is selected, mappers must accept it before mapping. The license must exist; an unknown license identifier blocks save.
- **Campaign and country tags:** Optional groupings that help discovery.

## Mapping types and interests

Select which feature categories the project expects (roads, buildings, waterways, land use, other) and any interest topics. At least one mapping type must be selected.

For tagging expectations per type, see [Tagging, presets, and quality assurance](../../validator/03-quality-assurance-and-tagging.md).

## Priority areas

Draw polygons to highlight higher-priority sub-areas inside the overall AOI. These appear as a distinct overlay on the mapper's task grid.

## Imagery, presets, and editors

- **Imagery:** A custom imagery URL or template, or the default. Imagery is consumed by mappers in their editor. A TMS URL starting with http is used as a template; otherwise a named imagery source is selected.
- **Imagery offset:** Optional `extra_id_params` can include an offset to align imagery with existing data.
- **iD presets and JOSM preset:** Allow-lists of feature templates. Malformed lists are ignored and fall back to the full set.
- **Editors:** Choose which editors are allowed for mapping and for validation (iD, JOSM, Potlatch, Field Papers, Custom, Rapid). At least one must be allowed for each, and a custom editor URL is required if Custom is selected.
- **Rapid and custom editor:** Manage name, URL, and description for a custom editor such as Rapid.

> **Needs verification — M-11:** The Rapid editor and custom editor options appear only when the project has been configured to allow them. Availability for mappers versus project managers is controlled by the project configuration.

## Additional settings

- **OSMCha filter ID** — Optional filter for validator QA linking.
- **Enforce random task selection** — When enabled, mappers must pick tasks at random and cannot freely choose.
- **Default language** — The language used when a requested locale is not available.
- **Mapping and validation editors:** configured separately.

## Publishing checklist

Before publishing, ensure: default-language fields are filled, at least one mapping type is selected, editors allow at least one choice, organization is set, and any required license is valid. Missing fields produce a validation message naming the missing item.

## See also

- [What the Tasking Manager is](../../general/01-what-is-tasking-manager.md) for context.
- [Editors and imagery](../../mapper/04-editors-imagery-and-gpx.md)
- [Project permissions and teams](./03-permissions-and-teams.md)
- [System configuration, i18n, and APIs](../../administrator/04-system-configuration.md)

## Sources

- LearnOSM administration guide, project edit components, and project model.
