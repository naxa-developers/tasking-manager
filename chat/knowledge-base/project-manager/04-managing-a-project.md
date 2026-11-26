---
id: KB-PM-04
title: Managing a project through its lifecycle
status: published
priority: P0
authoritative: false
topics:
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- states
- state-transitions
- restrictions
- troubleshooting
inventory_rows:
- INV-043
- INV-064
- INV-065
- INV-066
- INV-067
- INV-068
- INV-069
- INV-070
- INV-072
- INV-073
sources:
- guide: retrieval/sources/learnosm-tm-admin.json
- backend: backend/services/project_admin_service.py
- backend: backend/services/project_service.py
- backend: backend/services/validator_service.py
- backend: backend/services/mapping_service.py
- frontend: frontend/src/components/projectEdit/actionsForm.js
- backend: backend/services/messaging/message_service.py
---

# Managing a project through its lifecycle

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Save, test, and publish

After configuring, save and test. Publishing runs validation that checks the default language information, mapping types, editors, organization, and license. Missing items produce an explanatory error. Draft projects are only visible to managers, as described in [Project status and lifecycle](../../general/04-project-lifecycle-and-status.md).

## Cloning a project

Cloning creates a draft copy with its area, tasks, and settings reused. You become the author of the clone; it must be published separately. You can optionally mark the clone as sandbox or target a different database.

- **Who can clone:** Organization managers and administrators who can create projects.
- **Who cannot:** Mappers and validators who are not organization managers.

## Featuring and unfeaturing

Project managers can feature a project to highlight it on discovery pages, and unfeature it to remove the highlight. Idempotency checks prevent featuring an already featured project or unfeaturing one that is not featured.

## Transferring ownership

Project ownership can be transferred to another user who is an organization manager for the owning organization or an administrator. The transfer is transactional and a notification is sent to the new owner.

- **Who can transfer:** Administrators, the current author, or organization managers for the owning organization.
- **Who cannot:** Other mappers or team members. If the current user is not permitted, the error is a permission error; if the new owner is not a manager or administrator, the error indicates invalid new owner.

## Bulk operations

Project managers and administrators can run bulk actions that affect many tasks while preserving history and adjusting counters:

- **Map all tasks** — marks eligible tasks as mapped.
- **Validate all mapped tasks** — marks mapped tasks as validated.
- **Invalidate all validated tasks** — marks validated tasks as invalidated.
- **Reset all bad imagery** — returns tasks marked Bad imagery to Ready and resets the bad-imagery counter.
- **Reset all tasks** — returns tasks to Ready while preserving history and zeroing progress counters.

Regular mappers cannot run these actions.

## Messaging

Project managers can send a broadcast message to all contributors who have mapped or validated on that project. The message is formatted from Markdown and sent in the background. Only managers for that project can broadcast.

Project questions and comments from mappers appear on the project's detail page; managers can respond there.

## Deletion

A project can only be deleted when it has no completed work — that is, every task is still Ready. If any task is in another state, deletion is blocked. Only organization managers and administrators can delete.

## Other status moves

Project status changes (for example publish → archive) follow the same permission and validation rules as configuration. Archiving does not delete data.

## See also

- [Project status and lifecycle](../../general/04-project-lifecycle-and-status.md)
- [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md)
- [Statistics, contributions, and activity](../../general/10-statistics-contributions-and-history.md)

## Sources

- LearnOSM administration guide, project administration and project services, validator and mapping services, grid service, and messaging service.
