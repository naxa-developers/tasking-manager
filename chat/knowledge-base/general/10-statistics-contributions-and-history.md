---
id: KB-GEN-10
title: Statistics, contributions, and activity
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- preconditions
inventory_rows:
- INV-097
- INV-098
- INV-099
- INV-100
- INV-101
- INV-102
- INV-121
- INV-122
- INV-123
sources:
- backend: backend/services/stats_service.py
- backend: backend/services/project_service.py
- backend: backend/models/postgis/task.py
- frontend: frontend/src/components/projectDetail/statusBox.js
- frontend: frontend/src/components/projectDetail/timeline.js
- frontend: frontend/src/components/userDetail
- guide: retrieval/sources/learnosm-tasking-manager.json
---

# Statistics, contributions, and activity

## Project progress

Each project shows totals for how many tasks are mapped, validated, or marked as having bad imagery, alongside the total number of tasks. Percentages are calculated automatically from task states: mapped plus validated over total tasks minus tasks with bad imagery. You do not need to update these numbers yourself.

## Contribution timeline

The project's timeline shows per-day activity for mapped, validated, and invalidated tasks, with cumulative totals over time. Managers and mappers can use this to see how the project is advancing.

## Leaderboard and activity feed

A leaderboard lists contributors who have mapped or validated on the project, and an activity feed shows recent state changes — excluding plain comments — paginated ten at a time. Comments are available separately on each task.

## Task history

Each task has its own history showing locks, state changes, comments, and automatic releases, in order. You can use this to understand who did what and when.

## User statistics

Your profile shows how many tasks you have mapped, validated, or had invalidated, which countries you have contributed to, and which recent projects you have worked on. More detailed statistics can incorporate object counts from external statistics services and changeset counts, updated periodically when you map.

## Downloading project areas and task grids

For projects you are permitted to view, you can download the project's area of interest and its task grid as GeoJSON files. These downloads follow the same visibility rules as the project page.

## See also

- [Task states and lifecycle](./03-task-states-and-lifecycle.md)
- [Comments, task history, and managing your lock](../../mapper/05-comments-history-and-lock-management.md)

## Sources

- Statistics and project services, task model, status and timeline components, and user detail views.
