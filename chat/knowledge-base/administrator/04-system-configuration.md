---
id: KB-ADM-04
title: System configuration, i18n, and APIs
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- preconditions
- restrictions
- configuration-concepts
- troubleshooting
inventory_rows:
- INV-127
- INV-128
- INV-129
- INV-130
- INV-150
- INV-151
- INV-156
sources:
- backend: backend/services/settings_service.py
- backend: backend/services/license_service.py
- backend: backend/services/overpass_service.py
- backend: backend/services/task_annotations_service.py
- frontend: frontend/src/locales/en.json
- frontend: frontend/src/views/languages.js
- backend: backend/api/system
---

# System configuration, i18n, and APIs

## Languages and translations

The Tasking Manager is available in many languages. The frontend loads the available language list from the system, and the editor switches locale for presets and instructions.

- The system tracks supported languages with codes and language names. The default language fallback is English or the project's default locale.
- Projects store per-language information (name, short description, description, instructions, per-task instructions). See [Configuring a project](../../project-manager/02-configuring-a-project.md).

> **Needs verification — M-13:** Available interface languages and translation completeness vary by deployment. Language fallback behavior when a translation is incomplete is not guaranteed.

Project managers select which languages are available for a project; administrators manage translations.

## Licenses and mapper levels

- **Licenses:** Data licenses can be created and listed. Projects may require a specific license before a mapper can work on them. Deleting a license that is still used by a project is blocked.

- **Mapper levels:** Levels such as Beginner, Intermediate, and Advanced are configurable by administrators. Thresholds for progression live in system settings and are checked after mapping or validation activity.

## Campaigns, countries, and partners

Campaigns group organizations and projects under a shared theme, countries tag project location, and partners highlight collaborating organizations. Each has an administrative surface for creation and management.

## Banners and applications

- **Banners** can show informational or warning messages with agree/disagree and privacy policy links. Only administrators can publish banners.
- **Application keys** support legacy integrations. They are managed through the system administration interface.

## REST API

A REST API is available under `/api/v2/`. Authenticated requests include a `Token` header; read-only access is available for public resources without login, but mutations require authentication. The API supports locale via `Accept-Language`. Interactive documentation is available where the deployment exposes OpenAPI/Swagger.

## Pagination and geographic filtering

List endpoints support pagination with `page` and `per_page` (or similar) parameters. Some endpoints support geographic filters such as bounding boxes. Oversized bounding boxes are rejected with a `BBoxTooBig` error, and self-intersecting geometries are rejected as `SelfIntersectingAOI`.

## Grid and task geometry tools

Advanced workflows can interact with task geometries:

- **Intersecting tiles** — Provide an area of interest and a grid to find intersecting task tiles, optionally clipping the grid exactly to the area.
- **Task annotations** — Per-task JSON notes that can be added or updated, used by some project types to attach extra information to tasks.

These are advanced endpoints used by organization workflows and project managers.

## Image uploads

Image uploads for project or organization imagery allow certain image formats such as PNG, JPEG, WEBP, and GIF. Other formats are rejected. If no image service is configured on the deployment, uploads are not available.

## See also

- [What the Tasking Manager is](../../general/01-what-is-tasking-manager.md)
- [Configuring a project](../../project-manager/02-configuring-a-project.md)
- [Error codes and troubleshooting](../../general/13-error-codes-and-troubleshooting.md)

## Sources

- Settings, license, overpass, and task annotation services, locales, languages view, and system APIs.
