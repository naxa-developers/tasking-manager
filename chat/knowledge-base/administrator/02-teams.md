---
id: KB-ADM-02
title: Teams
status: published
priority: P1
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
- INV-085
- INV-086
- INV-087
- INV-088
- INV-090
sources:
- backend: backend/services/team_service.py
- backend: backend/models/postgis/team.py
- frontend: frontend/src/views/teams.js
- frontend: frontend/src/components/teamsAndOrgs
- guide: retrieval/sources/learnosm-tm-admin.json
---

# Teams

## What teams are

Teams group contributors. An organization can have many teams. Teams are used to restrict or grant access to mapping, validation, or project management, and to organize communication.

## Finding and viewing teams

Browse the teams list and filter by organization, manager, or member. Team visibility matters:

- **Public** teams are discoverable in search.
- **Private** teams only appear to members and organization managers.

Even when you can see a team in the list, its membership details may be limited if it is private and you are not a manager.

## Creating a team

- **Who can create:** Organization managers, administrators, or anyone the organization reports as permitted to manage it.
- **Who cannot:** Regular mappers who are not organization managers.

Creation requires an existing organization and a unique name within scope.

## Joining a team

Teams define how people join:

- **Open (ANY):** You become a member immediately.
- **Requires approval (BY_REQUEST):** Your request is pending until a team manager approves it. Team managers are notified of the request.
- **Invite-only (BY_INVITE):** You cannot request to join; a manager must invite you, and direct join requests are rejected with a message that the team is invite-only.

You cannot request to join a team you already belong to or have already requested. Some deployments also enforce a level requirement for joining; if you do not meet it, joining is rejected.

## Managing members

- **Who can manage:** Team managers, organization managers, and administrators.
- **Who cannot:** Regular members cannot manage membership; attempts return permission errors.

Managers can:

- Add a user by username and set their role (Manager or Member).
- Update a member's role.
- Approve or reject pending requests.
- Send invites and handle accept/reject.
- Remove a user from the team, or the user can leave on their own.

Permission errors include `UserNotTeamManager`, `ApproveJoinError`, and `RemoveUserError`.

## Team roles and project access

Teams are linked to projects with a specific role:

- **Mapper** — members can map when the project restricts mapping to teams.
- **Validator** — members can validate when validation is team-restricted (a mapper-only team is not sufficient).
- **Project Manager** — members can manage the project.

A team can be linked to the same project with different roles, but cannot be linked twice with the same role.

See [Project permissions and teams](../../project-manager/03-permissions-and-teams.md) for how these links are configured.

## Team announcements

Team managers can broadcast announcements to team members. Delivery respects individual announcement notification preferences; members who disabled announcements may not receive them.

## See also

- [Organizations](./01-organizations.md)
- [Project permissions and teams](../../project-manager/03-permissions-and-teams.md)
- [Roles and permissions — overview](../../general/05-roles-and-permissions-overview.md)

## Sources

- Team service and model, teams views, teams and organizations components, and LearnOSM administration guide.
