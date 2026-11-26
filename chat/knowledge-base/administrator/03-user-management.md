---
id: KB-ADM-03
title: User management and administration
status: published
priority: P1
authoritative: false
topics:
- how-to
- what-is
- role-capability-permissions
- negative-permissions
- preconditions
- restrictions
- troubleshooting
inventory_rows:
- INV-009
- INV-010
- INV-091
- INV-092
- INV-093
sources:
- backend: backend/services/users/user_service.py
- backend: backend/services/users/authentication_service.py
- backend: backend/models/postgis/user.py
- frontend: frontend/src/views/users.js
- frontend: frontend/src/views/userDetail.js
- backend: backend/api/system
---

# User management and administration

## Viewing users

You can list and search for users by username substring, mapper level, or role, and sort by statistics. Public profiles are viewable without login. Detailed profiles show mapper level, earned badges, statistics such as tasks mapped and validated, countries contributed to, and interests or top projects. Statistics may be refreshed from external counting services when a user maps.

- **Who can search:** Anyone can use the public user search for published information. Filtering by manager is restricted to authenticated organizational users.

## Listing and filtering

Administrators can view the full user list and may request more fields than anonymous search.

## Blocking

An administrator can set a user to read-only. A read-only user cannot map or validate; permission checks return the blocked reason when such a user tries to lock a task.

- **Who can block:** Administrators only.

> **Needs verification — M-03:** Account deletion anonymizes your profile to a placeholder name, clears personal details, and removes many associated records. Some related data such as messages and chat entries is rewritten or removed, and some aggregate history may be retained for project statistics. The exact scope follows the deployed version and is not detailed in product documentation.

## Deleting / anonymizing an account

- **Who can delete:** You can delete your own account. Administrators can delete any account.
- **Who cannot:** Non-administrators cannot delete other users.

Deletion anonymizes your profile to a placeholder like `user_{id}`, clears city, country, email, profile picture, gender, and social identifiers, revokes licenses, removes associated messages, and demotes administrative roles. Some history may be retained for project statistics.

## Role elevation

User roles affect system permissions:

- Only administrators can assign the Administrator role. Regular managers cannot escalate someone to Administrator.
- Unknown role values are rejected.

Errors include `OnlyAdminAccess`, `NeedAdminRole`, and `UnknownUserRole` when the caller lacks permission or sends an invalid role.

## Administrative sections

The system has additional administrative surfaces such as organization delete, team administration, banner configuration, application keys, and license or mapper-level or badge configuration. These are restricted to administrators and return `OnlyAdminAccess` for other users.

## See also

- [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md)
- [Mapper levels and badges](../../general/07-mapper-levels-and-badges.md)
- [Privacy, security, and data governance](../../administrator/05-privacy-and-security.md)

## Sources

- User service and authentication service, user model, user search and detail views, and system administration APIs.
