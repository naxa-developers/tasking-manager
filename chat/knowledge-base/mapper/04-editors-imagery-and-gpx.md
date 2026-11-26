---
id: KB-MAP-04
title: Editors and imagery
status: published
priority: P0
authoritative: false
topics:
- what-is
- how-to
- preconditions
- states
- restrictions
- troubleshooting
- configuration-concepts
inventory_rows:
- INV-020
- INV-021
- INV-026
- INV-112
- INV-113
- INV-114
- INV-115
- INV-116
- INV-117
- INV-118
- INV-119
- INV-120
sources:
- guide: retrieval/sources/learnosm-id-editor.json
- guide: retrieval/sources/learnosm-josm.json
- backend: backend/models/postgis/project.py
- frontend: frontend/src/components/editor.js
- frontend: frontend/src/components/rapidEditor.js
- frontend: frontend/src/utils/idEditorContext.js
- frontend: frontend/src/components/taskSelection/imagery.js
---

# Editors and imagery

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

## Which editors can I use?

The project specifies which editors are allowed. Common options:

- **iD** — Browser-based, guided, launched from the Tasking Manager.
- **JOSM** — Desktop editor requiring installed JOSM with remote control enabled.
- **Potlatch and Field Papers** — Supported on some projects but less commonly used.
- **Rapid and Custom** — Appear only when the project has been configured to allow them.

You can set a preferred editor in your profile, but the project determines the allowed set.

> **Needs verification — M-11:** The Rapid editor and custom editor options appear only when the project has been configured to allow them. Availability for mappers versus project managers is controlled by the project configuration.

## iD editor behavior

When launched, iD loads the task area, locale-appropriate presets, the suggested changeset comment, and any custom imagery or offset configured for the project. The task boundary may appear as an overlay to guide you so you do not edit far outside the task.

## JOSM

For JOSM, ensure remote control is enabled and that your editor can reach the Tasking Manager. Extra editor parameters configured for the project are passed through.

## Imagery

Each project may specify custom imagery — often a TMS URL or template — or fall back to a default such as Bing.

- **Background selection:** Choose the suggested custom imagery or a standard source in the editor.
- **Imagery offset:** Some projects include an offset to align imagery with existing OSM data. The offset is applied when you open the editor and cleared when no offset is configured.
- **Fallbacks:** If imagery is empty, the preset list is missing, or a task download fails, the editor falls back silently: background may switch to the default, offset is reset, preset filters are cleared, or a subtle log is recorded. This is not a hard error — check the imagery menu on the task.

## Presets

Projects may limit which presets (feature templates) are available in iD via preset allow-lists. If the preset configuration is missing or malformed, presets reset to the full set.

## GPX overlay

Some tasks offer a GPX file of the task boundary to side-load into your editor for guidance. It is loaded as an overlay layer; failure to load shows a message but does not block mapping.

## Restrictions

- Using imagery or presets not configured for the project is generally not possible unless the editor allows adding sources manually.
- GPX download errors are non-fatal; you can still map without the overlay.

## See also

- [Mapping a task: lock → edit → save → submit](./03-mapping-a-task.md)
- [OSM concepts for Tasking Manager users](../general/02-osm-concepts-for-tasking-manager-users.md)
- [Configuring a project](../../project-manager/02-configuring-a-project.md)

## Sources

- iD and JOSM guides, editor components, project model imagery and editor fields, and imagery helpers.
