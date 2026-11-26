---
id: KB-GEN-06
title: Private projects and access control (authoritative)
status: published
priority: P0
authoritative: true
topics:
- what-is
- role-capability-permissions
- negative-permissions
- preconditions
- restrictions
- troubleshooting
inventory_rows:
- INV-074
- INV-080
- INV-140
sources:
- backend: backend/services/project_service.py
- backend: backend/models/postgis/project.py
- backend: backend/services/project_search_service.py
- frontend: frontend/src/components/projectDetail/visibilityBox.js
- guide: retrieval/sources/learnosm-tm-admin.json
---

# Private projects and access control (authoritative)

This is the authoritative reference for private and draft visibility.

## What private means

A project can be marked **private** so that only a defined set of people can see and work on it. Private projects do not appear in public search results or map views for other users, and attempts to open their task grid or download their task data return a 403 error for unauthorized users.

## Who can see and work on a private, published project

The allowed set is the union of:

- Users explicitly on the **allowed list** for that project,
- Members of **teams assigned to the project** (any role configured for the project),
- The **project author**,
- **Organization managers** for the project's organization,
- **Administrators**.

Everyone else — including logged-in mappers who are not on the list or in an assigned team — receives a Private Project error and cannot view the project, its tasks, or its downloads. Guests cannot view private projects at all.

## Draft projects

Draft projects are unpublished. Only the author, organization managers, assigned team managers, and administrators can view a draft. Regular mappers and guests do not see drafts in search and receive an error if they try to open one.

## Practical consequences

- **Search and discovery:** private and draft projects are excluded from public listings.
- **Task grid:** the grid can only be fetched for projects you are permitted to view.
- **Downloads:** task grid and data downloads follow the same visibility rules as the project page.

## Restrictions and edge cases

- A project that restricts mapping or validation to teams must have at least one team assigned to the appropriate role; otherwise it cannot be saved.
- Being on the allowed list for a private project does not automatically grant validation permission — the project's level and team rules still apply when you try to lock a task.

## See also

- [Roles and permissions — overview](./05-roles-and-permissions-overview.md)
- [Reading the project page and selecting a task](../../mapper/02-project-page-and-task-selection.md)

## Sources

- Project and project-search services, project model, and LearnOSM administration guide privacy section.
