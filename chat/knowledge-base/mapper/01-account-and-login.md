---
id: KB-MAP-01
title: Creating an account, logging in, and managing your profile
status: published
priority: P0
authoritative: false
topics:
- how-to
- what-is
- role-capability-permissions
- negative-permissions
- preconditions
- states
- troubleshooting
inventory_rows:
- INV-001
- INV-002
- INV-003
- INV-004
- INV-005
- INV-007
- INV-008
sources:
- guide: retrieval/sources/learnosm-tm-user.json
- guide: retrieval/sources/learnosm-tasking-manager.json
- backend: backend/services/users/authentication_service.py
- backend: backend/services/users/user_service.py
- backend: backend/models/postgis/user.py
- frontend: frontend/src/views/login.js
- frontend: frontend/src/views/settings.js
- frontend: frontend/src/views/userDetail.js
---

# Creating an account, logging in, and managing your profile

## How do I create an account and log in?

You need an OpenStreetMap account. Choose Sign up or Log in in the header, which redirects you to OpenStreetMap to create or authorize your account. After granting the Tasking Manager limited access, you are returned and can start mapping.

> **Needs verification — M-12:** LearnOSM screenshots and older guides may show an earlier Tasking Manager interface. This knowledge base follows the Tasking Manager version described in the current frontend code; some visual differences may exist.

### Prerequisites

- A valid OpenStreetMap account and willingness to authorize the Tasking Manager.

### Who can log in and who cannot

- **Who can:** Anyone with an OSM account.
- **Who cannot:** Guests who have not logged in cannot lock tasks, comment, or edit. They can still browse public, published projects.

## Session and token

Once logged in you receive a session token that authenticates subsequent requests. If the token expires or becomes invalid you will see an authentication error and need to log in again.

## Managing your profile

After logging in, open your user menu and choose Settings or view your profile. You can:

- Edit your display name, city, country, picture, gender, social handles, and bio.
- Choose which notifications you receive (mentions, project activity, team broadcasts, task comments, validation of your work).
- Set your preferred editor (iD, JOSM, Potlatch, Field Papers, Rapid, or Custom where available).
- Select interests that help find projects relevant to you.

### Who can edit a profile

- **Who can:** You can edit your own profile.
- **Who cannot:** You cannot edit another user's profile; unauthenticated users cannot change profiles.

## Email verification

If you add an email address, the system can send you a verification link. Clicking the link confirms your address. Some notification emails depend on verification. Verification links expire.

## Expert mode

You can toggle expert mode in your settings. It does not by itself grant extra mapping or validation permissions.

## Account deletion and blocking

- You can request deletion of your account, which anonymizes your profile. Upon deletion your personal details are cleared and some associated records are rewritten or removed.

> **Needs verification — M-03:** Account deletion anonymizes your profile to a placeholder name, clears personal details, and removes many associated records. Some related data such as messages and chat entries is rewritten or removed, and some aggregate history may be retained for project statistics. The exact scope follows the deployed version and is not detailed in product documentation.

- Administrators can block a user by setting them to read-only. Blocked users cannot map or validate.

## Troubleshooting

- **Invalid token:** Your session expired — log in again.
- **Cannot save profile:** Ensure you are logged in and the field values are valid.

## See also

- [Roles and permissions — overview](../general/05-roles-and-permissions-overview.md)
- [Messages, notifications, and project Q&A](../general/09-communication-and-notifications.md)

## Sources

- LearnOSM Tasking Manager and user guides, authentication and user services, and login, settings, and user detail views.
