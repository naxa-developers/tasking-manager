---
id: KB-GEN-15
title: Frequently asked questions (FAQ)
status: published
priority: P1
authoritative: false
topics:
- what-is
- how-to
- role-capability-permissions
- troubleshooting
- configuration-concepts
inventory_rows:
- INV-FAQ-01
- INV-FAQ-02
- INV-FAQ-03
- INV-FAQ-04
- INV-FAQ-05
- INV-FAQ-06
- INV-FAQ-07
- INV-FAQ-08
- INV-FAQ-09
- INV-FAQ-10
- INV-FAQ-11
- INV-FAQ-12
- INV-FAQ-13
- INV-FAQ-14
- INV-FAQ-15
- INV-FAQ-16
- INV-FAQ-17
- INV-FAQ-18
- INV-FAQ-19
- INV-FAQ-20
- INV-FAQ-21
- INV-FAQ-22
- INV-FAQ-23
- INV-FAQ-24
- INV-FAQ-25
- INV-FAQ-26
- INV-FAQ-27
- INV-FAQ-28
- INV-FAQ-29
- INV-FAQ-30
- INV-FAQ-31
- INV-FAQ-32
- INV-FAQ-33
- INV-FAQ-34
- INV-FAQ-35
- INV-FAQ-36
- INV-FAQ-37
sources:
- guide: retrieval/sources/learnosm-tm-user.json
- guide: retrieval/sources/learnosm-tm-admin.json
- guide: retrieval/sources/learnosm-tasking-manager.json
- wiki: retrieval/sources/osm-wiki-tasking-manager.json
- wiki: retrieval/sources/osm-wiki-hot.json
- documentation: docs/index.md
- frontend: frontend/src/views/home.js
- frontend: frontend/src/views/settings.js
- backend: backend/services/users/user_service.py
- backend: backend/services/project_service.py
- backend: backend/services/project_admin_service.py
- backend: backend/services/team_service.py
- backend: backend/models/postgis/statuses.py
---

# Frequently asked questions (FAQ)

The Tasking Manager FAQ collects short answers to common questions from new and returning contributors. It is written for all roles and always cites the source guide: if an answer is not in the LearnOSM Tasking Manager guides, it is marked **Not covered in LearnOSM TM guides (secondary)** and points to the canonical Tasking Manager or OpenStreetMap resource instead of guessing.

## General Questions

### What is Tasking Manager?

Tasking Manager is the HOT tool that divides an area of interest into tasks to coordinate collaborative mapping on OpenStreetMap, preventing overlap and tracking quality via validation. The LearnOSM Tasking Manager Mapper Guide and Administrator Guide both open by describing the Tasking Manager as the essential coordinator between OpenStreetMap (the data), the Tasking Manager (the workflow), and an editor such as iD/JOSM/Rapid.

### How do I sign up for an account?

Click **Sign up** on `tasks.hotosm.org` (or any community instance), provide your name and email, and create an OpenStreetMap account when redirected to `openstreetmap.org`. Then return and **Log in** to authorize limited access. See [Creating an account, logging in, and managing your profile](./mapper/01-account-and-login.md) for prerequisites.

### I forgot my password. How can I reset it?

Not covered in LearnOSM TM guides (secondary) — password reset is handled by your OpenStreetMap.org account, not the Tasking Manager. Use **Forgot password** on `openstreetmap.org` to reset the OSM password you use to log in.

### What types of mapping projects are available on Tasking Manager?

Projects vary by humanitarian need (for example road or building mapping), difficulty (`beginner`, `intermediate`, `advanced`), interests, priority, campaign, organization, and location. Use **Explore projects → More filters** to narrow by these groupings, as described in [Finding work: project discovery and filtering](./08-search-and-discovery.md).

### What's the difference between a beginner, intermediate, and advanced project?

Under **Edit project → Metadata/Permissions** an administrator sets the displayed difficulty and who can actually access the project. A **Beginner** project is open to any mapper, including those with fewer than 250 changesets; **Intermediate** and **Advanced** restrict access to mappers who meet a higher mapping level or team membership. Access is enforced via teams and levels.

### Do I need prior mapping knowledge to participate?

No — the Mapper Guide implies beginners can start with **beginner** projects by following the project instructions. No prior knowledge is required for those; intermediate and advanced projects are reserved for more experienced mappers.

## Account Management

### How do I update my profile information?

In the language/user menu choose **Settings** or your profile. There you can view messages, edit your display name, city, country, picture, gender, social handles and bio, choose which notifications you receive, set your preferred editor, select interests, and manage notifications. See personalization in the Settings view.

### Can I use Tasking Manager on mobile devices?

Not covered in LearnOSM TM guides (secondary) — no mobile-specific guidance is given in the current guides. The web interface is responsive, but mapping editors (iD, JOSM, Rapid) are desktop-focused.

### Where do I find my contributor stats?

Monitor progress from the **Contributions Timeline** graph at the bottom of the project overview page. Your personal history and project contributions are also visible from your profile/history.

### Can I change the email address linked to my account?

Yes — open **Settings** and update your email address. If verification is enabled, a verification link will be sent.

### How do I delete or deactivate my Tasking Manager account?

Not covered in LearnOSM TM guides (secondary) — account deletion is handled via OpenStreetMap.org and the Tasking Manager account settings, not described in the current LearnOSM guides. In code this anonymizes the profile and clears personal details (with some aggregate history retained).

### Can I link my Tasking Manager account with other platforms like GitHub or Slack?

Not covered in LearnOSM TM guides (secondary) — only the OpenStreetMap account is linked. Slack `mapper-support` is a separate communication channel for help, not an account link.

## Technical Support

### What browsers are supported by Tasking Manager?

Not covered in LearnOSM TM guides (secondary) — browser support is not documented in the current guides; use a modern browser.

### How do I contact technical support?

See **Getting help** in the Mapper Guide and the task **Comments** thread on a project. For broader help write to `mapper-support@hotosm.org` or join the HOT Slack `mapper-support` channel via `slack.hotosm.org`.

### What should I do if the Tasking Manager page doesn't load properly?

Not covered in LearnOSM TM guides (secondary) — general web troubleshooting (refresh, check connectivity, try a different browser) applies, but is not documented in the LearnOSM guides.

### Are there known issues with specific satellite imagery in the editor?

Check **Considerations concerning imagery** in the Administrator Guide: in most areas **Esri** or **Bing** imagery is suitable; check imagery across your area, consider custom TMS via **Custom** imagery, and note that alignment/offset can vary across space — inspect several locations and document the best approach in instructions.

### Where can I report bugs or glitches in the interface?

Not covered in LearnOSM TM guides (secondary) — report via the HOT Tasking Manager GitHub repository issues, not described in the current LearnOSM guides.

## Features and Functionality

### How do I navigate the Tasking Manager interface?

Use the main navigation: **Explore projects** lists projects with a map and list view; a project's **overview page** shows description, instructions, organization, and progress; the **project tasks page** has tabbed **Tasks** (`All`, `Available for mapping`, `Ready for validation`, `Unavailable`) and **Instructions**; the task action page locks and opens an editor.

### How do I perform mapping on Tasking Manager?

Go to a project, read its description, click **Contribute**, select a task → **Lock for mapping** → open an editor (iD, JOSM, Rapid, or Custom) → map the features asked for in instructions → **save** edits to OpenStreetMap → **Submit task** (optionally comment). This mirrors the **Quick Start Guide** and **Mapping Process** in the Mapper Guide.

### Can I integrate Tasking Manager with other tools or services?

Yes — under **Edit project → Settings/Custom editor** an administrator can link a custom editor URL; projects also reference external imagery via **Custom** TMS and link OSM data to tools via export. General integrations are not a single setting.

### Where do I get information regarding how statistics on the HOT Tasking Manager were calculated?

Not covered in LearnOSM TM guides (secondary) — statistics calculation is not documented in the current guides; see the statistics/history documentation for the deployment.

### Where do I find documentation about the HOT Tasking Manager API?

Not covered in LearnOSM TM guides (secondary) — the API is documented separately from the LearnOSM user/admin guides (see developer documentation for the instance).

## Security and Privacy

### What security measures does Tasking Manager have in place?

Not covered in LearnOSM TM guides (secondary) — security measures are not detailed in the current guides (authentication via OpenStreetMap OAuth, role-based permissions, and read-only blocking are the user-visible controls).

### What data does the Tasking Manager collect about me?

Not covered in LearnOSM TM guides (secondary) — the guides list OSM account data (name, email) and contributions, but a full data inventory is not in the LearnOSM guides.

### Is my mapping activity visible to others?

Mapping activity is partially visible via the **Contributions/History** on the project tasks page and OSM history; task comments are public via `@` mentions. Broader OSM contribution visibility follows the OSM model and is not fully detailed in the LearnOSM guides (secondary).

### Who has access to the information I submit?

Who can access info depends on project **permissions** set by administrators under **Edit project → Permissions** (teams and levels control who can map/validate). The guide notes draft/private projects restrict visibility accordingly.

### How can I request deletion of my personal data?

Not covered in LearnOSM TM guides (secondary) — the deletion process is not documented in the current guides; contact the HOT instance administrators and see OSM data-deletion guidance.

## Roles, organizations and conduct

### How do I become a validator?

There is no separate validator account: who may validate is set per project, and the project page shows it. A project can require a minimum mapper level for validation (often Intermediate), and it can limit validation to members of the teams it assigns the **Validator** or **Project Manager** role. So to validate a project, raise your mapper level by mapping (see **Mapper levels and badges**), and, if the project validates by team, join that team from the **Teams** page: depending on the team you can join directly, ask to join, or need an invitation from its managers. Nobody except an administrator can validate a task they mapped themselves.

### How do I get project manager rights or create a new project?

Only organization managers and administrators can create projects. To create projects for an organization, ask one of its organization managers (or a Tasking Manager administrator) to add you as a manager of that organization. To manage an existing project without creating new ones, its managers can assign a team you are in the **Project Manager** role on that project; the person who created a project also manages it.

### How do I get my organization added to the Tasking Manager?

Only administrators can create organizations. Contact the administrators of the Tasking Manager you use; on the HOT Tasking Manager, start with the support contacts in **How do I contact technical support?**. Once the organization exists, its managers can add other managers and create teams and projects for it.

### How do I report a user?

The Tasking Manager has no "report user" button. Report spam, abuse or deliberately harmful mapping to the administrators of the Tasking Manager you use (on the HOT Tasking Manager, through the support contacts in **How do I contact technical support?**), and tell the project's managers by @mentioning them in the project's **Questions and Comments**. Administrators can block an account, which makes it read-only so it can no longer map or validate. For problems with someone's OpenStreetMap edits or messages, use **Report this user** on their openstreetmap.org profile page.

## Feedback and Updates

### How can I provide feedback or suggest features?

Provide feedback via `mapper-support@hotosm.org` or the HOT Slack `mapper-support` channel; you can also use the task **Comments** with `@` mentions to contact a mapper or manager — see **Getting help** (secondary).

### How often is the Tasking Manager updated?

Not covered in LearnOSM TM guides (secondary) — release cadence is not documented in the current guides; see the HOT Tasking Manager release notes and GitHub for versions.

### What are the system requirements for using Tasking Manager?

Not covered in LearnOSM TM guides (secondary) — system requirements are not documented in the current LearnOSM guides; a modern browser and an OSM account are sufficient for the web interface.

### Is there a mobile app for Tasking Manager?

Not covered in LearnOSM TM guides (secondary) — no mobile app is described; the web interface is the supported access.

### Who do I call if I have a mapathon on the go and something goes wrong with the Tasking Manager?

Contact `mapper-support@hotosm.org` or join the HOT Slack `mapper-support` channel — see **Getting help** in the User Guide (secondary). The Administrator Guide's **Be responsive** section also notes managers should monitor messages during a mapathon.

### Is there a public roadmap for Tasking Manager development?

Not covered in LearnOSM TM guides (secondary) — the roadmap is not in the current guides; see the HOT Tasking Manager GitHub for development plans.

## See also

- [What the Tasking Manager is](./general/01-what-is-tasking-manager.md)
- [Creating an account, logging in, and managing your profile](./mapper/01-account-and-login.md)
- [Finding work: project discovery and filtering](./general/08-search-and-discovery.md)
- [Editing with an editor and handling imagery](./mapper/04-editors-imagery-and-gpx.md)
- [Project and task permissions](../project-manager/03-permissions-and-teams.md)
- [Organizations and campaign membership](../administrator/01-organizations.md)

## Sources

- LearnOSM Tasking Manager Mapper Guide and Administrator Guide (current, `hotosm/learnosm` `gh-pages`), OSM Wiki Tasking Manager, HOT working groups, and the application frontend/backend views listed in sources.
