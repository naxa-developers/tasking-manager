---
id: KB-ADM-05
title: Privacy, security, and data governance
status: published
priority: P1
authoritative: false
topics:
- what-is
- role-capability-permissions
- negative-permissions
- preconditions
- restrictions
- troubleshooting
inventory_rows:
- INV-141
- INV-142
- INV-143
- INV-144
- INV-145
sources:
- backend: backend/services/users/authentication_service.py
- backend: backend/services/users/user_service.py
- backend: backend/services/messaging/message_service.py
- frontend: frontend/src/components/projectDetail/visibilityBox.js
- backend: backend/api/system/image_upload.py
- backend: backend/services/mapswipe_service.py
---

# Privacy, security, and data governance

## Visibility in search and on the project page

Project visibility follows the same rules everywhere: search listings, map view, task grid, and downloads all enforce the same check. See [Private projects and access control](../../general/06-private-projects-and-access-control.md) for the full allowed set. Anonymous users never see private or draft projects.

## Authentication

The Tasking Manager authenticates you via your OpenStreetMap account using OAuth. You grant limited access in an OSM consent screen before the system receives a session. That session authorizes your editor to save changes to OpenStreetMap under your OSM account.

## Roles and team governance

- **Who can elevate roles:** Only administrators can assign the Administrator role to another user (error `NeedAdminRole` if you lack permission, `OnlyAdminAccess` or `UnknownUserRole`/`UnknownAddRole` if the role value is invalid).
- **Who can manage organizations and teams:** See [Organizations](./01-organizations.md) and [Teams](./02-teams.md).
- **Who is blocked:** Users set to read-only by an administrator cannot map or validate. See [User management and administration](./03-user-management.md).

## Data retention and account deletion

> **Needs verification — M-03:** Account deletion anonymizes your profile to a placeholder name, clears personal details, and removes many associated records. Some related data such as messages and chat entries is rewritten or removed, and some aggregate history may be retained for project statistics. The exact scope follows the deployed version and is not detailed in product documentation.

Deleting your own account, or an administrator deleting another account, follows a transactional anonymization. Not all historical mapping contributions are removed.

## File uploads

Uploads of imagery or organization logos allow only a small set of image types, such as `png`, `jpeg`, `webp`, and `gif`. Requests with other types return `UnsupportedFile`. If the deployment has not configured an image service, the error `UndefinedImageService` is returned. Uploads must include a filename; otherwise `MissingFilename` is returned.

## External service CSRF

Integrations that fetch statistics from external services use a CSRF-aware flow that fetches a token, includes `Referer` and `Origin`, and retries once on a 403 where supported. If no CSRF token is offered by the external service, the request proceeds without it.

> **Needs verification — M-05:** Partner organizations and their visibility on the project or campaign pages depend on the deployment. Some partner fields are managed only by administrators.

## Notification privacy

Message delivery respects your notification preferences. You can choose to suppress categories such as mentions, team announcements, and validation notices. Suppressed categories are not delivered to your inbox or by email.

## See also

- [Private projects and access control](../../general/06-private-projects-and-access-control.md)
- [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md)
- [Error codes and troubleshooting](../../general/13-error-codes-and-troubleshooting.md)

## Sources

- Authentication and user services, messaging service, image upload handling, and organization/team components.
