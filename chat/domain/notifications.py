from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from loguru import logger

from chat.domain._rows import _attr, _int_or_none, _iso_day
from chat.domain.auth import readable_project_ids
from chat.domain.evidence import DomainStatus, EvidenceBase, quoted
from chat.domain.links import inbox_url

NOTIFICATIONS_OPERATION = "get_notifications"
NOTIFICATIONS_PROVENANCE = "messages (the asker's TM inbox, read-only)"

# Matches the notifications endpoint default page size.
_MAX_NOTIFICATIONS = 10

# Plain reads only. TM's own unread helper (Notification.get_unread_message_count)
# INSERTs a notifications row on first use, so the chat path must not call it.
_COUNTS_QUERY = """
    SELECT COUNT(*) AS total,
           COUNT(*) FILTER (WHERE read = false) AS unread
    FROM messages
    WHERE to_user_id = :user_id
"""

_RECENT_QUERY = """
    SELECT m.subject, m.message_type, m.date AS sent_date, m.read, m.project_id,
           COALESCE(pi_locale.name, pi_default.name) AS project_title
    FROM messages m
    LEFT JOIN projects p ON p.id = m.project_id
    LEFT JOIN project_info pi_locale
        ON pi_locale.project_id = p.id AND pi_locale.locale = 'en'
    LEFT JOIN project_info pi_default
        ON pi_default.project_id = p.id AND pi_default.locale = p.default_locale
    WHERE m.to_user_id = :user_id
    ORDER BY m.date DESC, m.id DESC
    LIMIT :limit
"""

_TYPE_NAMES = {
    1: "system",
    2: "project broadcast",
    3: "mention",
    4: "task validated",
    5: "task invalidated",
    6: "team join request",
    7: "team invitation",
    8: "task comment",
    9: "project chat",
    10: "project activity",
    11: "team broadcast",
}

_TAG_RE = re.compile(r"<[^>]+>")


def plain_subject(subject: Any) -> str:
    """Message subjects are stored as HTML (anchors with inline styles)."""
    text = html.unescape(_TAG_RE.sub("", str(subject or "")))
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class NotificationEntry:
    subject: Optional[str] = None
    message_type: Optional[str] = None
    sent_date: str = ""
    read: Optional[bool] = None
    project_title: Optional[str] = None


@dataclass(frozen=True)
class NotificationsEvidence(EvidenceBase):
    """The asker's own TM inbox: unread total and the latest messages."""

    status: DomainStatus
    user_id: int
    operation: str = NOTIFICATIONS_OPERATION
    unread: Optional[int] = None
    notifications_total: Optional[int] = None
    notifications: Tuple[NotificationEntry, ...] = ()
    provenance: str = NOTIFICATIONS_PROVENANCE

    _CONTEXT_FIELD = "user_id"
    _CITATION_SCOPE = "user"
    _CITATION_KIND = "notifications"
    _CITATION_TITLE = "User {id} notifications"
    _CITATION_HEADING = "user_notifications"
    _CITATION_SOURCE = {
        "path": "backend/models/postgis/message.py",
        "symbol": "Message",
    }

    def _scope_id(self) -> Any:
        return self.user_id

    def _notification_line(self, entry: NotificationEntry) -> str:
        parts = [quoted(entry.subject, 100) if entry.subject else "(no subject)"]
        if entry.message_type:
            parts.append(f"type: {entry.message_type}")
        if entry.sent_date:
            parts.append(f"sent: {entry.sent_date}")
        if entry.read is not None:
            parts.append("read" if entry.read else "unread")
        if entry.project_title:
            parts.append(f"project: {quoted(entry.project_title, 60)}")
        return " | ".join(parts)

    def _body_lines(self) -> List[str]:
        lines: List[str] = [f"inbox: {inbox_url()}"]
        if self.unread is not None:
            lines.append(f"unread_messages_in_inbox: {self.unread}")
        if self.notifications_total is not None:
            lines.append(f"messages_in_inbox_total: {self.notifications_total}")
        if self.notifications:
            shown = self.notifications[:_MAX_NOTIFICATIONS]
            label = "latest_messages (newest first"
            if self.notifications_total is not None and self.notifications_total > len(
                shown
            ):
                label += f", showing {len(shown)} of {self.notifications_total})"
            else:
                label += f", complete list, {len(shown)} items)"
            lines.append(label + ":")
            lines.extend(
                f"{position}. {self._notification_line(entry)}"
                for position, entry in enumerate(shown, start=1)
            )
        elif self.notifications_total == 0:
            lines.append("latest_messages: none")
        return lines


async def get_notifications_evidence(user_id: int, db: Any) -> NotificationsEvidence:
    """Read-only inbox summary for the asker (plain SELECTs only)."""
    try:
        counts = await db.fetch_one(query=_COUNTS_QUERY, values={"user_id": user_id})
        rows = await db.fetch_all(
            query=_RECENT_QUERY,
            values={"user_id": user_id, "limit": _MAX_NOTIFICATIONS},
        )
        # A message names a project the asker may no longer be able to read;
        # keep the message but drop that project's name.
        readable = await readable_project_ids(
            user_id, [_attr(row, "project_id") for row in rows or []], db
        )
    except Exception:
        logger.exception(f"user {user_id} notifications fetch failed")
        return NotificationsEvidence(status="UNAVAILABLE", user_id=user_id)

    notifications = tuple(
        NotificationEntry(
            subject=plain_subject(_attr(row, "subject")) or None,
            message_type=_TYPE_NAMES.get(_int_or_none(_attr(row, "message_type"))),
            sent_date=_iso_day(_attr(row, "sent_date")),
            read=_attr(row, "read"),
            project_title=(
                _attr(row, "project_title")
                if _int_or_none(_attr(row, "project_id")) in readable
                else None
            ),
        )
        for row in rows or []
    )
    return NotificationsEvidence(
        status="OK",
        user_id=user_id,
        unread=_int_or_none(_attr(counts, "unread")),
        notifications_total=_int_or_none(_attr(counts, "total")),
        notifications=notifications,
    )
