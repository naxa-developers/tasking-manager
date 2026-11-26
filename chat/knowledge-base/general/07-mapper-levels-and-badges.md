---
id: KB-GEN-07
title: Mapper levels, badges, and progression (authoritative)
status: published
priority: P1
authoritative: true
topics:
- what-is
- states
- preconditions
- restrictions
inventory_rows:
- INV-094
- INV-095
- INV-096
sources:
- backend: backend/models/postgis/mapping_level.py
- backend: backend/models/postgis/mapping_badge.py
- backend: backend/services/mapping_levels.py
- backend: backend/services/mapping_badges.py
- backend: backend/services/users/user_service.py
- frontend: frontend/src/views/levels.js
- frontend: frontend/src/views/badges.js
---

# Mapper levels and badges (authoritative)

## Mapper levels

Mapper levels describe experience. Typical deployments use Beginner, Intermediate, and Advanced. Each level has an ordering — a higher level satisfies any lower-level requirement. Projects may set a minimum mapping level or minimum validation level; you must meet or exceed that level to lock a task for the relevant action.

- **Who can view levels:** Anyone can view level definitions.
- **Who can change levels:** Only administrators can create or edit levels.
- **Who can move between levels:** The system updates levels automatically based on your mapping statistics after you complete tasks. Lower levels cannot self-promote arbitrarily.

## Badges

Badges are achievements earned by meeting statistical milestones. They are assigned automatically by the system when your statistics satisfy their requirements. You can view badges assigned to you.

> **Needs verification — M-02:** Badge names, icons, and the exact statistics required to earn each badge vary by Tasking Manager deployment. This guide describes how badges work in general; check your profile page or ask an administrator for the catalog used here.

## How level progression works

After you finish mapping or validation, the system checks whether new badges have been earned and whether your level threshold is met. If so, your level advances. On some deployments, level changes may involve an approval or voting step.

> **Needs verification — M-04:** Promotion between mapper levels can involve an approval or voting step on some deployments. Who can vote and what quorum is required is configuration-dependent and not documented in the sources used for this guide.

## Restrictions

- A project can require Intermediate for validation while allowing Beginner for mapping — the two thresholds are independent.
- Your level is checked each time you try to lock a task; being promoted does not retroactively affect locks you already hold.

## See also

- [Roles and permissions — overview](./05-roles-and-permissions-overview.md) — how level gates are evaluated.
- [Validating tasks](../../validator/01-validation-workflow.md)

## Sources

- Mapping level and badge models, mapping level and badge services, user service, and profile views.
