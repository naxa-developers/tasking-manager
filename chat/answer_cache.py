"""Per-worker cache of documentation answers to repeated first-turn questions.

Only answers that came purely from the knowledge base are stored (route KB,
no conversation history, a normal answer): they are the same for everyone, so
serving one to another user reveals nothing. Live-data, mixed, follow-up and
action answers are never cached. The key includes the knowledge-base build,
so a re-index invalidates every entry.
"""

from __future__ import annotations

import re
import threading
import time
import unicodedata
from collections import OrderedDict
from pathlib import Path
from typing import Any, Optional, Tuple

from chat.env import env_float

_MAX_ENTRIES = 512
_DEFAULT_TTL_SECONDS = 6 * 3600.0

_entries: "OrderedDict[str, Tuple[float, Any]]" = OrderedDict()
_lock = threading.Lock()


def _ttl() -> float:
    return env_float("RAG_ANSWER_CACHE_TTL", _DEFAULT_TTL_SECONDS)


def _kb_build() -> str:
    """Identity of the knowledge-base build behind the answers."""
    from chat.retrieval import CHUNKS_PATH

    try:
        stat = Path(CHUNKS_PATH).stat()
    except OSError:
        return "none"
    return f"{stat.st_size}:{int(stat.st_mtime)}"


def normalize(question: str) -> str:
    """Case-, accent-, punctuation- and spacing-insensitive form of a question."""
    text = unicodedata.normalize("NFKD", question or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _key(question: str) -> Optional[str]:
    normalized = normalize(question)
    if not normalized:
        return None
    return f"{_kb_build()}|{normalized}"


def cacheable(turn: Any, history: Any) -> bool:
    return (
        not history
        and getattr(turn, "route", None) == "KB"
        and getattr(turn, "reason", None) == "ok"
        and not getattr(turn, "degraded", False)
        and bool(getattr(turn, "answer", ""))
    )


def get(question: str) -> Optional[Any]:
    ttl = _ttl()
    key = _key(question)
    if ttl <= 0 or key is None:
        return None
    with _lock:
        entry = _entries.get(key)
        if entry is None:
            return None
        stored_at, turn = entry
        if time.monotonic() - stored_at > ttl:
            del _entries[key]
            return None
        _entries.move_to_end(key)
        return turn


def put(question: str, turn: Any) -> None:
    ttl = _ttl()
    key = _key(question)
    if ttl <= 0 or key is None:
        return
    with _lock:
        _entries[key] = (time.monotonic(), turn)
        _entries.move_to_end(key)
        while len(_entries) > _MAX_ENTRIES:
            _entries.popitem(last=False)


def clear() -> None:
    with _lock:
        _entries.clear()
