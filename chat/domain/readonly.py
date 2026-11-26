"""Read-only access for the chat evidence path.

Every domain op receives a ``ReadOnlyDb`` instead of the pooled connection, and
the backend services it calls receive the same object. Anything that is not a
plain read is refused before it reaches Postgres. ``chat.domain.dispatch`` also
runs the ops inside a READ ONLY transaction, so Postgres itself rejects a write
that slipped past this check. Two independent layers, because a hidden write
in a backend helper (``Notification.get_unread_message_count`` inserts a row)
is exactly the kind of thing code review misses.
"""

from __future__ import annotations

import re
from typing import Any

_READ_START = re.compile(r"^\s*\(*\s*(select|with)\b", re.I)
# Also catches data-modifying CTEs (WITH x AS (DELETE ...)) and SELECT ... FOR
# UPDATE. Values are bound parameters, so user text never reaches this string;
# quoted literals are removed before the scan anyway.
_WRITE_WORD = re.compile(
    r"\b(insert|update|delete|merge|truncate|alter|drop|create|grant|revoke|"
    r"copy|call|vacuum|refresh|lock|nextval|setval|pg_advisory_lock)\b",
    re.I,
)
_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")


class ReadOnlyViolation(PermissionError):
    """A write was attempted on the chat evidence path."""


def check_read_only(query: Any) -> None:
    """Raise unless ``query`` is a single plain read."""
    text = _STRING_LITERAL.sub("''", str(query))
    if not _READ_START.match(text) or _WRITE_WORD.search(text):
        raise ReadOnlyViolation("the chat evidence path is read-only")


class ReadOnlyDb:
    """The database handle domain ops (and the services they call) receive."""

    __slots__ = ("_db",)

    def __init__(self, db: Any) -> None:
        self._db = db

    async def fetch_all(self, query: Any, values: Any = None) -> Any:
        check_read_only(query)
        return await self._db.fetch_all(query=query, values=values)

    async def fetch_one(self, query: Any, values: Any = None) -> Any:
        check_read_only(query)
        return await self._db.fetch_one(query=query, values=values)

    async def fetch_val(self, query: Any, values: Any = None, column: Any = 0) -> Any:
        check_read_only(query)
        return await self._db.fetch_val(query=query, values=values, column=column)

    async def iterate(self, query: Any, values: Any = None):
        check_read_only(query)
        async for row in self._db.iterate(query=query, values=values):
            yield row

    async def execute(self, *args: Any, **kwargs: Any) -> Any:
        raise ReadOnlyViolation("the chat evidence path is read-only")

    async def execute_many(self, *args: Any, **kwargs: Any) -> Any:
        raise ReadOnlyViolation("the chat evidence path is read-only")

    def transaction(self, *args: Any, **kwargs: Any) -> Any:
        # Only write helpers open their own transactions in this codebase.
        raise ReadOnlyViolation("the chat evidence path is read-only")

    def connection(self, *args: Any, **kwargs: Any) -> Any:
        raise ReadOnlyViolation("the chat evidence path cannot open connections")
