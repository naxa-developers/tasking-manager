---
id: KB-GEN-08
title: 'Finding work: project discovery and filtering'
status: published
priority: P0
authoritative: false
topics:
- what-is
- how-to
- preconditions
- restrictions
inventory_rows:
- INV-011
- INV-012
- INV-013
- INV-014
sources:
- backend: backend/services/project_search_service.py
- frontend: frontend/src/views/home.js
- frontend: frontend/src/components/projects/filters
- guide: retrieval/sources/learnosm-tm-user.json
- guide: retrieval/sources/learnosm-tasking-manager.json
---

# Finding work: project discovery and filtering

## How do I find a project?

Go to Explore Projects. By default you see published projects you are permitted to view. Draft and private projects you are not permitted to see do not appear.

## How do I search?

- **Text search:** Type part of a project name or description, or a project identifier such as `#1234`, and press Enter. Search looks inside project descriptions and matches identifiers.
- **Browse the map:** Switch to the map view to see where projects are located. Clusters show how many projects are in an area — zoom in to see individual projects.

## How do I filter projects?

Use the filters above the project list. You can combine filters:

- **Difficulty:** Easy, Moderate, or Challenging — set by the project manager to guide mappers of different experience levels.
- **Status:** Published or Archived.
- **Priority:** Urgent, High, Medium, or Low.
- **Mapping types:** Roads, Buildings, Waterways, Land Use, or Other — what the project asks you to map.
- **Campaign, Organization, Country, Interests:** Groupings chosen by project managers.

Filters respect visibility: a private project may exist but still not appear unless you are on its allowed list or in an assigned team.

## How do I sort and export results?

Sort the list by priority, creation date, or last update. You can also download the current result as a data file for analysis outside the Tasking Manager.

## Prerequisites and restrictions

- No login is needed to browse public projects.
- Login is needed to see private projects you have access to and to lock tasks.
- You cannot view draft projects unless you are the author, an organization manager, an assigned team manager, or an administrator.

## See also

- [What the Tasking Manager is](./01-what-is-tasking-manager.md)
- [Reading the project page and selecting a task](../../mapper/02-project-page-and-task-selection.md)

## Sources

- Project search service, home view, project filter components, and LearnOSM discovery guides.
