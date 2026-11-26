---
id: KB-GEN-04
title: Project status and lifecycle (authoritative)
status: published
priority: P0
authoritative: true
topics:
- what-is
- states
- state-transitions
- preconditions
- restrictions
inventory_rows:
- INV-071
sources:
- backend: backend/models/postgis/statuses.py
- backend: backend/models/postgis/project.py
- backend: backend/services/project_admin_service.py
- documentation: docs/developers/tmschema.md
- guide: retrieval/sources/learnosm-tm-admin.json
---

# Project status and lifecycle (authoritative)

This is the authoritative reference for project status. Other guides link here.

## Project status

| Status | What you see |
|---|---|
| **Draft** | Only the author, organization managers, assigned team managers, and administrators can view it. It does not appear in public search for regular mappers. |
| **Published** | Visible to mappers according to its access rules. This is the normal working state. |
| **Archived** | Kept for history but no longer presented as active work. Tasks remain as they were. |

## Publishing requirements

A project cannot be published unless its default language information is fully filled in: name, short description, description, and instructions must be provided, and at least one mapping type and editor must be selected, and it must belong to an organization. If any required field is missing, the publish action fails with a message about the missing information.

## Deletion and archiving

- **Archiving** does not delete tasks or history; it simply marks the project as no longer active.
- **Deletion** is only allowed when the project has no completed work — that is, every task is still in the Ready state. If any task has been mapped, validated, or marked as bad imagery, deletion is blocked. Only organization managers and administrators can delete.

## Sandbox and database variants

Some projects are marked as **sandbox** for practice; they behave like regular projects but are intended for learning. The underlying database is normally OpenStreetMap; a small number of deployments use a separate database such as OpenHistoricalMap for historical mapping.

## See also

- [Creating a new project](../../project-manager/01-creating-a-project.md)
- [Managing a project through its lifecycle](../../project-manager/04-managing-a-project.md)

## Sources

- Project model, project administration service, and LearnOSM administration guide.
