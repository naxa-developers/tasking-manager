---
id: KB-VAL-02
title: Mapping issues and invalidation history
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- states
- preconditions
- troubleshooting
inventory_rows:
- INV-041
- INV-042
sources:
- backend: backend/models/postgis/task.py
- backend: backend/services/mapping_issues_service.py
- backend: backend/services/validator_service.py
- frontend: frontend/src/components/taskSelection/multipleTaskHistories.js
- wiki: retrieval/sources/osm-wiki-quality-assurance.json
---

# Mapping issues and invalidation history

## Mapping issue categories

When a validator marks a task as invalidated, they can record **mapping issues** with counts per category — for example, buildings not traced or roads misaligned — to explain what needs correction. The categories are managed by the system; project managers select which categories are available.

- **Who can annotate issues:** Validators who are unlocking a task as Invalidated.
- **When:** Only during the Invalidated transition is the issue payload recorded. Validated transitions do not carry mapping issues.

## Invalidation history lifecycle

Each invalidation creates an **invalidation history entry** that tracks:

- Who mapped the task and when,
- Who invalidated it and when,
- Whether the issue has been closed,
- Who later re-validated it.

An open entry is created when a task is invalidated. It remains open (`is_closed = false`) until a validator later marks that task as validated, which closes the entry. Duplicate open entries are handled by keeping only the most recent — older duplicates are closed automatically.

Invalidation history powers follow-ups such as per-user invalidated-task lists.

## Bulk operations for managers

Project managers and administrators can perform bulk actions that affect validation state across many tasks while preserving history:

- **Invalidate all validated tasks** — resets validated counters.
- **Validate all mapped tasks** — promotes mapped tasks to validated.
- **Reset all bad imagery** — returns tasks marked bad imagery to Ready and resets the bad-imagery counter.
- **Reset all tasks** — preserves history but returns tasks to Ready and zeroes progress counters.

These are manager-only actions. Regular mappers cannot run them.

## See also

- [Validating tasks](./01-validation-workflow.md)
- [Task states and lifecycle](../../general/03-task-states-and-lifecycle.md)
- [Managing a project through its lifecycle](../../project-manager/04-managing-a-project.md)

## Sources

- Task model and invalidation history, mapping issue category service, validator service, and quality assurance guides.
