from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, ClassVar, Dict, List, Literal, Optional, Tuple

from chat.guard import escape_fence, neutralize_untrusted, neutralize_untrusted_block

DomainStatus = Literal["OK", "UNAUTHORIZED", "NOT_FOUND", "TIMEOUT", "UNAVAILABLE"]

_BLOCK_CHARS_DEFAULT = 2000
_TRUNCATION = "\n[truncated: further items not shown]"


def _block_char_limit() -> int:
    """Max chars per rendered evidence block (0 = uncapped)."""
    raw = os.environ.get("RAG_EVIDENCE_MAX_CHARS", "")
    try:
        limit = int(raw)
    except (TypeError, ValueError):
        return _BLOCK_CHARS_DEFAULT
    if limit == 0:
        return 0
    return limit if limit >= 200 else _BLOCK_CHARS_DEFAULT


def safe_value(value: Any, limit: int = 0) -> str:
    """Neutralize one rendered value: no injection text, newlines or fences.

    ``|`` is the column separator of list rows, so it cannot appear inside a
    value (a project named "x | status: ARCHIVED" must not forge a column).
    ``limit`` > 0 truncates to that many characters.
    """
    text = neutralize_untrusted(str(value if value is not None else ""))
    text = escape_fence(text).replace("|", "/")
    if limit > 0 and len(text) > limit:
        text = text[: max(1, limit - 1)].rstrip() + "…"
    return text


def quoted(value: Any, limit: int = 0) -> str:
    """User-written text (names, titles, descriptions) as a quoted value.

    Quotes mark where untrusted text starts and ends, so "Kathmandu status:
    archived" reads as a name, not as a field.
    """
    return '"' + safe_value(value, limit).replace('"', "'") + '"'


def safe_block(value: Any, limit: int = 0) -> str:
    """Multi-line user-written text (project instructions, descriptions).

    Keeps line breaks so lists stay lists, withholds injection phrasing,
    neutralizes prompt-fence tags, and indents every line so the text cannot
    start a line that looks like an evidence field.
    """
    text = neutralize_untrusted_block(str(value if value is not None else ""))
    text = escape_fence(text)
    if limit > 0 and len(text) > limit:
        text = text[: max(1, limit - 1)].rstrip() + "…"
    return "\n".join(f"    {line}" if line else "" for line in text.split("\n"))


def as_of_now() -> str:
    """The as-of stamp for evidence read live, minute precision, UTC."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _cap_block(block: str) -> str:
    """Cap a block on a line boundary and say that the rest was cut."""
    limit = _block_char_limit()
    if limit <= 0 or len(block) <= limit:
        return block
    room = max(0, limit - len(_TRUNCATION))
    cut = block[:room]
    if "\n" in cut:
        cut = cut[: cut.rindex("\n")]
    return f"{cut.rstrip()}{_TRUNCATION}"


# Short and marker-like on purpose: a sentence-shaped banner gets echoed into
# the answer by small models. Provenance stays in citations, not the prompt.
_HEADER = "[live Tasking Manager data]"


class EvidenceBase:
    """Prompt/citation rendering shared by the domain evidence dataclasses."""

    status: DomainStatus
    operation: str
    provenance: str

    _CONTEXT_FIELD: ClassVar[str] = "project_id"
    # How the context value is labelled in the prompt ("project: #42").
    _CONTEXT_LABEL: ClassVar[str] = "project"
    _CITATION_SCOPE: ClassVar[str] = "project"
    _CITATION_KIND: ClassVar[str] = ""
    _CITATION_TITLE: ClassVar[str] = ""
    _CITATION_HEADING: ClassVar[str] = ""
    _CITATION_SOURCE: ClassVar[Dict[str, str]] = {}
    # Scope-less citations (site-wide evidence) override these templates.
    _CITATION_ID_TEMPLATE: ClassVar[str] = "tm:{scope}:{ident}:{kind}"
    _CITATION_DOC_TEMPLATE: ClassVar[str] = "tasking_manager:{scope}:{ident}"

    @property
    def authorized(self) -> bool:
        return self.status == "OK"

    def _body_lines(self) -> List[str]:
        return []

    def project_ids(self) -> Tuple[int, ...]:
        """Every project id this evidence renders, for the dispatch-level
        visibility check.

        The default covers the common shape, a ``projects`` tuple of entries
        with a ``project_id``. Evidence that names projects any other way must
        override this.
        """
        ids: List[int] = []
        for entry in getattr(self, "projects", None) or ():
            project_id = getattr(entry, "project_id", None)
            if isinstance(project_id, int) and not isinstance(project_id, bool):
                ids.append(project_id)
        return tuple(ids)

    def _as_of(self) -> str:
        """When the data was read; cached evidence sets ``as_of`` itself."""
        stamp = getattr(self, "as_of", None)
        return str(stamp) if stamp else as_of_now()

    def _context_line(self) -> Optional[str]:
        if self._CONTEXT_FIELD == "user_id":
            return None
        value = getattr(self, self._CONTEXT_FIELD, None)
        if value is None:
            return None
        if self._CONTEXT_FIELD in ("project_id", "team_id"):
            return f"{self._CONTEXT_LABEL}: #{safe_value(value, 16)}"
        return f"{self._CONTEXT_LABEL}: {quoted(value, 120)}"

    def to_prompt_block(self) -> str:
        """Small structured block for the LLM. Empty unless authorized."""
        if not self.authorized:
            return ""
        lines = [_HEADER, f"as_of: {self._as_of()}"]
        context = self._context_line()
        if context:
            lines.append(context)
        lines.extend(self._body_lines())
        return _cap_block("\n".join(lines))

    def _scope_id(self) -> Any:
        raise NotImplementedError

    def to_citation(self) -> Dict[str, Any]:
        """Audit citation persisted server-side (never raw rows)."""
        ident = self._scope_id()
        context = {
            "scope": self._CITATION_SCOPE,
            "ident": ident,
            "kind": self._CITATION_KIND,
        }
        return {
            "id": self._CITATION_ID_TEMPLATE.format(**context),
            "title": self._CITATION_TITLE.format(id=ident),
            "doc_id": self._CITATION_DOC_TEMPLATE.format(**context),
            "heading": self._CITATION_HEADING,
            "source_refs": [dict(self._CITATION_SOURCE)],
            "commit": None,
            "status": self.status,
        }
