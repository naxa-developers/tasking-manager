---
id: KB-GEN-09
title: Messages, notifications, and project Q&A
status: published
priority: P0
authoritative: false
topics:
- what-is
- how-to
- role-capability-permissions
- negative-permissions
- preconditions
- troubleshooting
inventory_rows:
- INV-103
- INV-104
- INV-105
- INV-106
- INV-107
- INV-108
sources:
- backend: backend/services/messaging/message_service.py
- backend: backend/services/notification_service.py
- backend: backend/models/postgis/message.py
- backend: backend/models/postgis/notification.py
- frontend: frontend/src/views/messages.js
- frontend: frontend/src/views/notifications.js
- frontend: frontend/src/components/comments
- guide: retrieval/sources/learnosm-tm-user.json
---

# Messages, notifications, and project Q&A

## Inbox and notifications

Your inbox holds messages sent to you by the system and by other contributors. Each message has a subject, body, project and task context where applicable, and a read state. A badge shows how many unread messages you have.

- **Who can read:** Only you can read your inbox. You cannot read another user's inbox.
- **Who can be notified:** The system sends messages such as welcome notes when you join, validation notes when your mapped task is reviewed, mentions when someone tags you, and broadcasts from project managers to all contributors.

> **Needs verification — M-09:** Notifications are available in an inbox. Whether updates are delivered by live push or periodic polling depends on the deployment.

## Notification preferences

In your settings you can choose which kinds of notifications you receive — for example mentions, project activity, team broadcasts, task comments, and validation or invalidation of tasks you mapped. Disabling a category suppresses both inbox delivery and email for that category. You can change these at any time.

## Email

If you provided an email address, the system can also send email alerts for inbox messages, depending on your preferences and whether your email address is verified. Verification uses a token sent to your email. Well-known templates exist for welcome and validation/invalidation notes.

## Project Q&A and @-mentions

- **Project questions and comments:** From a project's detail page, any authenticated user who can view the project can post a question or comment. Project managers can respond there.
- **Task comments and @-mentions:** When working on a task you can leave a comment. If you mention another user with `@username`, that user receives a mention notification, unless they mentioned themselves or they have disabled that category. Guests cannot post comments.

## Who can message contributors

Project managers can send a broadcast message to all contributors who have mapped or validated on that project. The message is formatted from Markdown and sent as a background job. Only managers for that project can do this; other mappers cannot broadcast to contributors.

## See also

- [Comments, task history, and managing your lock](../../mapper/05-comments-history-and-lock-management.md)
- [Error codes and troubleshooting](./13-error-codes-and-troubleshooting.md)

## Sources

- Messaging and notification services, message and notification models, messages and notifications views, comments components, and LearnOSM tasking guides.
