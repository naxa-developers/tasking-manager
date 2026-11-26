from __future__ import annotations

import asyncio
import math
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, List, Optional, Sequence, Tuple

from loguru import logger

from chat.domain._rows import _attr
from chat.domain.auth import readable_project_ids
from chat.domain.evidence import quoted
from chat.domain.links import project_url
from chat.domain.project_lookup import recent_projects_lines, resolve_project_name
from chat.domain.readonly import ReadOnlyDb
from chat.domain.registry import OPS_BY_NAME, Fetcher, Op

_DEFAULT_OP_TIMEOUT_SECONDS = 5.0
_MAX_OP_TIMEOUT_SECONDS = 30.0

# Lines that tell the model an op produced nothing, so silence is never read
# as "none". "Not found" and "not allowed" share one wording on purpose: the
# answer must not reveal whether a private project exists.
_NOTE_HEADER = "[live Tasking Manager data: what could not be included]"
_NOTE_EMPTY = "no data available for this request"
_NOTE_FAILED = "could not be loaded right now"

_SUBJECT_QUERY = """
    SELECT COALESCE(pi_locale.name, pi_default.name) AS name
    FROM projects p
    LEFT JOIN project_info pi_locale
        ON pi_locale.project_id = p.id AND pi_locale.locale = 'en'
    LEFT JOIN project_info pi_default
        ON pi_default.project_id = p.id AND pi_default.locale = p.default_locale
    WHERE p.id = :project_id
"""


def op_timeout() -> float:
    """Per-op budget (``RAG_DOMAIN_TIMEOUT``) so one slow read cannot stall a turn."""
    raw = os.environ.get("RAG_DOMAIN_TIMEOUT", "")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return _DEFAULT_OP_TIMEOUT_SECONDS
    if not math.isfinite(value) or value <= 0:
        return _DEFAULT_OP_TIMEOUT_SECONDS
    return min(value, _MAX_OP_TIMEOUT_SECONDS)


def _timeout_for(op: Op) -> float:
    """The op's own budget when it declares a longer one, else the default."""
    default = op_timeout()
    if op.timeout is None:
        return default
    return min(max(op.timeout, default), _MAX_OP_TIMEOUT_SECONDS)


@dataclass(frozen=True)
class DomainOutcome:
    """Merged evidence for a DOMAIN or BOTH turn.

    ``block`` holds only evidence the asker is allowed to see. ``notes`` lists
    the ops that produced nothing, so the answer can say so instead of
    guessing; it never distinguishes "not found" from "not allowed".
    """

    status: Optional[str] = None
    block: str = ""
    citations: Tuple[Dict[str, Any], ...] = ()
    project_id: Optional[int] = None
    op_statuses: Tuple[str, ...] = ()
    notes: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "OK"


@asynccontextmanager
async def _transaction(db: Any, **options: Any) -> AsyncIterator[None]:
    """A transaction (or savepoint when nested) on handles that support one.

    Read-only work never needs to commit, so it always ends in a rollback.
    Test doubles without ``transaction`` run the body without one.
    """
    start = getattr(db, "transaction", None)
    if start is None:
        yield
        return
    transaction = start(**options)
    await transaction.start()
    try:
        yield
    finally:
        try:
            await transaction.rollback()
        except Exception:
            logger.warning("chat evidence transaction did not close cleanly")


async def _call(
    op: Op,
    fetcher: Fetcher,
    user_id: int,
    project_id: Optional[int],
    db: Any,
    filters: Dict[str, str],
) -> Any:
    """Invoke one fetcher using the call shape its scope declares."""
    if op.scope == "personal":
        return await fetcher(user_id, db)
    if op.takes_filters:
        return await fetcher(user_id, project_id, db, filters)
    return await fetcher(user_id, project_id, db)


async def _render_if_visible(evidence: Any, user_id: int, db: Any) -> Tuple[str, str]:
    """(status, block), dropping evidence that names a project the asker can't read.

    Each op filters its own lists so totals stay honest. This is the second
    line of defence: if an op ever lists a project the asker may not read, the
    whole block is dropped and the bug is logged.
    """
    ids = tuple(pid for pid in evidence.project_ids() if pid is not None)
    if ids:
        readable = await readable_project_ids(user_id, ids, db)
        hidden = sorted(set(ids) - readable)
        if hidden:
            logger.error(
                f"domain {evidence.operation} rendered {len(hidden)} project(s) "
                "the asker cannot read; evidence dropped"
            )
            return "UNAVAILABLE", ""
    return evidence.status, evidence.to_prompt_block()


async def _run_op(
    op: Op,
    user_id: int,
    project_id: Optional[int],
    filters: Dict[str, str],
    db: Any,
) -> Tuple[str, str, Optional[Dict[str, Any]]]:
    """One op inside its savepoint, timeout and render boundary; never raises."""
    try:
        fetcher = op.load()
    except Exception:
        logger.exception(f"domain op {op.name!r} failed to load")
        return "UNAVAILABLE", "", None

    read_only = ReadOnlyDb(db)
    try:
        # A savepoint per op: one op's timeout or SQL error rolls back only
        # its own work and leaves the read-only transaction usable.
        async with _transaction(db):
            evidence = await asyncio.wait_for(
                _call(op, fetcher, user_id, project_id, read_only, filters),
                timeout=_timeout_for(op),
            )
            if not evidence.authorized:
                return evidence.status, "", None
            # Rendering stays inside the boundary: a broken renderer fails one op.
            status, block = await _render_if_visible(evidence, user_id, read_only)
            if not block:
                return status, "", None
            return status, block, evidence.to_citation()
    except asyncio.TimeoutError:
        logger.warning(f"domain {op.name} timed out after {_timeout_for(op):.1f}s")
        return "TIMEOUT", "", None
    except Exception:
        logger.exception(f"domain {op.name} failed")
        return "UNAVAILABLE", "", None


async def _subject_line(project_id: int, db: Any) -> str:
    """'project: #42 "Name" — <url>' for a project the asker was authorized on."""
    try:
        row = await ReadOnlyDb(db).fetch_one(
            query=_SUBJECT_QUERY, values={"project_id": project_id}
        )
    except Exception:
        logger.exception(f"project {project_id} name lookup failed")
        row = None
    name = _attr(row, "name") if row is not None else None
    label = f"project: #{project_id}"
    if name:
        label += f" {quoted(name, 120)}"
    return f"{label} — {project_url(project_id)}"


_HEADER_LOOKUP = "[live Tasking Manager data: which project]"


async def _find_project(
    user_id: int, name: Optional[str], db: Any
) -> Tuple[Optional[int], Tuple[str, ...]]:
    """(project id, lines) for a project-scoped question with no number."""
    read_only = ReadOnlyDb(db)
    try:
        async with _transaction(db):
            if name:
                resolution = await resolve_project_name(user_id, name, read_only)
                return resolution.project_id, resolution.lines
            return None, await recent_projects_lines(user_id, read_only)
    except Exception:
        logger.exception("project lookup failed")
        return None, (
            "which_project: ask for the project number (tasks.hotosm.org/projects/<number>)",
        )


def _merge_status(statuses: Sequence[str]) -> Optional[str]:
    """One status for the turn: OK wins, otherwise the first specific failure."""
    if not statuses:
        return None
    if "OK" in statuses:
        return "OK"
    for status in ("UNAUTHORIZED", "TIMEOUT", "UNAVAILABLE"):
        if status in statuses:
            return status
    return "NOT_FOUND"


def _note(op: Op, status: str) -> Optional[str]:
    label = op.name.replace("_", " ")
    if status in ("TIMEOUT", "UNAVAILABLE"):
        return f"{label}: {_NOTE_FAILED}"
    if status in ("NOT_FOUND", "UNAUTHORIZED"):
        return f"{label}: {_NOTE_EMPTY}"
    return None


async def collect(
    user_id: int,
    ops: Sequence[str],
    project_id: Optional[int],
    filters: Optional[Dict[str, str]],
    db: Any,
) -> DomainOutcome:
    """Run every selected op, in router order, inside one read-only transaction."""
    selected = [OPS_BY_NAME[name] for name in ops if name in OPS_BY_NAME]
    if not selected:
        return DomainOutcome(project_id=project_id)

    blocks: List[str] = []
    citations: List[Dict[str, Any]] = []
    statuses: List[str] = []
    op_statuses: List[str] = []
    notes: List[str] = []
    project_evidence = False
    filters = dict(filters or {})

    # READ ONLY at the database: any write that slips past ReadOnlyDb fails.
    async with _transaction(db, readonly=True):
        if project_id is None and any(op.needs_project_id for op in selected):
            # A project op without a project number: resolve a name to one
            # project the asker can read, or ask which project is meant.
            lookup = await _find_project(user_id, filters.get("project_name"), db)
            project_id, lookup_lines = lookup
            if lookup_lines:
                blocks.append("\n".join([_HEADER_LOOKUP, *lookup_lines]))
            if project_id is None:
                selected = [op for op in selected if not op.needs_project_id]
        for op in selected:
            status, block, citation = await _run_op(
                op, user_id, project_id, dict(filters), db
            )
            statuses.append(status)
            op_statuses.append(f"{op.name}:{status}")
            if block:
                blocks.append(block)
                if op.scope != "personal" and op.scope != "filter" and project_id:
                    project_evidence = True
            else:
                note = _note(op, status)
                if note:
                    notes.append(note)
            if citation is not None:
                citations.append(citation)

        if project_evidence and project_id:
            # Only after an op was authorized on this project: naming it
            # reveals nothing the asker can't already see.
            blocks.insert(0, await _subject_line(project_id, db))

    merged = _merge_status(statuses)
    logger.info(f"rag_domain ops={','.join(op_statuses)} status={merged}")
    return DomainOutcome(
        status=merged,
        block="\n\n".join(blocks),
        citations=tuple(citations),
        project_id=project_id,
        op_statuses=tuple(op_statuses),
        notes="\n".join([_NOTE_HEADER, *notes]) if notes else "",
    )
