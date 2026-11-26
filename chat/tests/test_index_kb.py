"""index_kb --truncate: a fresh database has nothing to empty; real errors abort."""

from __future__ import annotations

import chat.config
from chat.kb.scripts import index_kb


class _Cursor:
    def __init__(self, existing, fail_truncate=False):
        self.existing = existing
        self.fail_truncate = fail_truncate
        self.truncated = []
        self._row = None

    def execute(self, query, params=None):
        if query.startswith("SELECT to_regclass"):
            self._row = (params[0].strip('"') in self.existing,)
            return
        if query.startswith("TRUNCATE"):
            if self.fail_truncate:
                raise RuntimeError("permission denied")
            self.truncated.append(query.split('"')[1])

    def fetchone(self):
        return self._row


class _Connection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.autocommit = False

    def cursor(self):
        return self._cursor

    def close(self):
        pass


def _with(monkeypatch, cursor):
    monkeypatch.setattr(chat.config, "get_db_connection", lambda: _Connection(cursor))


def test_first_index_on_a_fresh_database_proceeds(monkeypatch) -> None:
    cursor = _Cursor(existing=set())
    _with(monkeypatch, cursor)
    assert index_kb._truncate_table("kb_nodes") is True
    assert cursor.truncated == []


def test_existing_table_is_emptied(monkeypatch) -> None:
    cursor = _Cursor(existing={"data_kb_nodes"})
    _with(monkeypatch, cursor)
    assert index_kb._truncate_table("kb_nodes") is True
    assert cursor.truncated == ["data_kb_nodes"]


def test_a_failed_truncate_aborts_the_index(monkeypatch) -> None:
    cursor = _Cursor(existing={"data_kb_nodes"}, fail_truncate=True)
    _with(monkeypatch, cursor)
    assert index_kb._truncate_table("kb_nodes") is False
