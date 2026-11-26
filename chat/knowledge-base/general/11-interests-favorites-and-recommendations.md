---
id: KB-GEN-11
title: Interests, favorites, and recommended projects
status: published
priority: P2
authoritative: false
topics:
- what-is
- how-to
- restrictions
inventory_rows:
- INV-006
- INV-109
- INV-110
- INV-111
sources:
- backend: backend/services/interests_service.py
- backend: backend/services/recommendation_service.py
- backend: backend/models/postgis/project.py
- frontend: frontend/src/views/interests.js
- frontend: frontend/src/components/projectDetail/favorites.js
- frontend: frontend/src/components/projectDetail/similarProjects.js
---

# Interests, favorites, and recommended projects

## Interests

Interests describe topics you care about, such as disaster response or community mapping. You can select interests in your profile, and project managers can assign interests to projects.

- **Who can set your interests:** You can set your own interests when authenticated. Guests cannot save interests.
- **Who can set project interests:** Project managers can assign interests to their projects.

Interests cannot be deleted while they are still assigned to a user or a project.

## Favorites

You can mark a project as a favorite to save it to your list. Only authenticated users can favorite; guests cannot. You can list the projects you have favorited from your profile.

## Recommended and similar projects

When viewing a project, you may see a list of similar projects. Similarity considers factors such as mapping types, country, categories, difficulty, and language. Only published projects are considered for recommendations. If fewer than two published projects exist, no recommendations are shown.

Similarity is computed from a matrix that is cached for a period of time; recently created projects may not appear immediately.

## Restrictions

- Interests that are still in use cannot be removed via the administration interface.
- Recommendations never include private or draft projects you are not permitted to view.

## See also

- [Finding work: project discovery and filtering](./08-search-and-discovery.md)
- [Creating an account, logging in, and managing your profile](../../mapper/01-account-and-login.md)

## Sources

- Interests and recommendation services, project model, and interests, favorites, and similar-projects components.
