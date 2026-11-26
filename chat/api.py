from __future__ import annotations

import asyncio
import json
import os
import time
from typing import Any, Dict, List, Literal, Optional

from databases import Database
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from loguru import logger
from pydantic import BaseModel, Field

from backend.db import db_connection, get_db
from backend.models.dtos.user_dto import AuthUserDTO
from backend.services.users.authentication_service import (
    login_required,
    login_required_optional,
)
from chat import answer_cache, sessions
from chat.concurrency import ModelBusy, model_slot
from chat.config import validate_chat_config
from chat.health import rag_health, rag_readiness
from chat.pipeline import Delta, Finished, Turn as TurnResult
from chat.pipeline import answer_prepared, prepare_turn, stream_prepared
from chat.rate_limit import RateLimitDecision, check_rate_limit

router = APIRouter(prefix="/rag", tags=["rag"])

MAX_QUESTION_CHARS = 4000
# /rag/ask takes history from the client: at most the turns a session would
# use (a question and an answer each), each message bounded.
MAX_HISTORY_MESSAGES = 2 * sessions.MAX_CONTEXT_TURNS
MAX_HISTORY_MESSAGE_CHARS = 8000

_BUSY_MESSAGE = "The assistant is busy. Try again in a moment."
_BUSY_RETRY_SECONDS = 10

_STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def _db_connection() -> Any:
    """A pooled connection for one short block of database work.

    The turn routes take no request-scoped connection: generation can run for
    minutes, and a pooled connection held through it starves the rest of the
    Tasking Manager on that worker. Each block opens its own connection and
    releases it before the model runs.
    """
    return db_connection.database.connection()


class CreateSessionDTO(BaseModel):
    title: str = Field(default="New chat", max_length=200)


class RenameSessionDTO(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class SessionDTO(BaseModel):
    id: str
    title: str
    user_id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    turn_count: int = 0


class TurnDTO(BaseModel):
    id: Optional[str] = None
    session_id: Optional[str] = None
    question: str
    answer: str
    route: Optional[str] = None
    ops: List[str] = Field(default_factory=list)
    project_id: Optional[int] = None
    reason: Optional[str] = None
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    model: Optional[str] = None
    candidate_count: int = 0
    created_at: Optional[str] = None
    # "up" / "down" when the owner rated this answer.
    feedback: Optional[str] = None
    # What the answer was based on, safe to show: documentation titles
    # (numbered like the [n] markers in the answer) and live-data labels.
    sources: List[Dict[str, Any]] = Field(default_factory=list)


class FeedbackDTO(BaseModel):
    rating: Literal["up", "down"]
    comment: Optional[str] = Field(default=None, max_length=500)


class SessionTurnsDTO(BaseModel):
    session: SessionDTO
    turns: List[TurnDTO]


class AskTurnDTO(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    stream: bool = False
    client_message_id: Optional[str] = Field(default=None, max_length=64)


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_HISTORY_MESSAGE_CHARS)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    # Bounded like a stored session's context; larger bodies get a 422.
    history: List[HistoryMessage] = Field(
        default_factory=list, max_length=MAX_HISTORY_MESSAGES
    )
    stream: bool = False

    def history_dicts(self) -> List[Dict[str, str]]:
        return [message.model_dump() for message in self.history]


def public_sources(citations: Any) -> List[Dict[str, Any]]:
    """The user-facing view of a turn's citations: no paths, ids or scores.

    Documentation passages keep their position (n) so an answer's [n] marker
    maps to the right document; live data is labelled once per kind.
    """
    sources: List[Dict[str, Any]] = []
    seen_live = set()
    n = 0
    for citation in citations or []:
        if not isinstance(citation, dict):
            continue
        title = str(citation.get("title") or "").strip()
        if citation.get("scope") == "kb":
            n += 1
            if title:
                sources.append(
                    {
                        "kind": "doc",
                        "n": n,
                        "title": title[:160],
                        "section": str(citation.get("heading") or "")[:160],
                    }
                )
        elif title and title not in seen_live:
            seen_live.add(title)
            sources.append({"kind": "live", "title": title[:160]})
    return sources


def _session_dto(row: Dict[str, Any]) -> SessionDTO:
    return SessionDTO(
        id=str(row.get("id")),
        title=row.get("title") or "New chat",
        user_id=row.get("user_id"),
        created_at=str(row["created_at"]) if row.get("created_at") else None,
        updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
        # The column predates turns; it now counts turns per session.
        turn_count=int(row.get("message_count") or 0),
    )


def _turn_dto(row: Dict[str, Any]) -> TurnDTO:
    return TurnDTO(
        id=str(row["id"]) if row.get("id") is not None else None,
        session_id=(
            str(row["session_id"]) if row.get("session_id") is not None else None
        ),
        question=row.get("question") or "",
        answer=row.get("answer") or "",
        route=row.get("route"),
        ops=list(row.get("ops") or []),
        project_id=row.get("project_id"),
        reason=row.get("reason"),
        citations=list(row.get("citations") or []),
        model=row.get("model"),
        candidate_count=int(row.get("candidate_count") or 0),
        created_at=str(row["created_at"]) if row.get("created_at") else None,
        feedback={1: "up", -1: "down"}.get(row.get("feedback")),
        sources=public_sources(row.get("citations")),
    )


def _from_result(
    result: TurnResult, question: str, session_id: Optional[int] = None
) -> TurnDTO:
    return TurnDTO(
        session_id=str(session_id) if session_id is not None else None,
        question=question,
        answer=result.answer,
        route=result.route,
        ops=list(result.ops),
        project_id=result.project_id,
        reason=result.reason,
        citations=result.citations,
        sources=public_sources(result.citations),
        model=result.model,
        candidate_count=result.candidate_count,
    )


def _busy() -> JSONResponse:
    """Every model slot on this worker stayed taken for the whole queue wait."""
    return JSONResponse(
        content={
            "Error": "Chat is busy",
            "detail": _BUSY_MESSAGE,
            "SubCode": "RAGBusy",
        },
        status_code=503,
        headers={"Retry-After": str(_BUSY_RETRY_SECONDS)},
    )


def _rate_limited(decision: RateLimitDecision) -> JSONResponse:
    retry_after = decision.retry_after
    if decision.unavailable:
        # The limiter could not count the turn, so it was refused (fail closed).
        return JSONResponse(
            content={
                "Error": "Chat temporarily unavailable",
                "detail": f"Try again in {retry_after} seconds.",
                "SubCode": "RAGUnavailable",
            },
            status_code=503,
            headers={"Retry-After": str(retry_after)},
        )
    return JSONResponse(
        content={
            "Error": "Rate limit exceeded",
            "detail": f"Too many chat turns. Try again in {retry_after} seconds.",
            "SubCode": "RAGRateLimited",
        },
        status_code=429,
        headers={"Retry-After": str(retry_after)},
    )


def _require_chat_config() -> None:
    """Return HTTP 500 when the deployment's chat model config is incomplete."""
    try:
        validate_chat_config()
    except Exception as exc:
        # Do not leak configuration values or provider details.
        logger.error("chat configuration invalid: {}", type(exc).__name__)
        raise HTTPException(
            status_code=500,
            detail="Chat model configuration is incomplete",
        ) from exc


def _chat_enabled() -> bool:
    """Feature flag; defaults to enabled for the existing deployment."""
    raw = (os.getenv("CHAT_ENABLED") or "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _require_chat_enabled() -> None:
    if not _chat_enabled():
        raise HTTPException(status_code=404, detail="Chat is disabled")


async def _is_admin(user: Optional[AuthUserDTO], db: Any) -> bool:
    if user is None:
        return False
    try:
        role = await db.fetch_val(
            query="SELECT role FROM users WHERE id = :user_id",
            values={"user_id": user.id},
        )
    except Exception:
        return False
    return role == 1  # UserRole.ADMIN


def _probe_response(payload: Dict[str, Any], ok: bool, detailed: bool) -> JSONResponse:
    """Status code for probes; the diagnostics themselves for admins only."""
    content = payload if detailed else {"status": payload.get("status")}
    return JSONResponse(content=content, status_code=200 if ok else 503)


@router.get("/health")
async def health(
    db: Database = Depends(get_db),
    user: Optional[AuthUserDTO] = Depends(login_required_optional),
):
    """Deployment diagnostics. 503 when the KB index itself is unavailable."""
    payload = await rag_health(db)
    ok = payload.get("status") in ("ok", "degraded")
    return _probe_response(payload, ok, await _is_admin(user, db))


@router.get("/ready")
async def ready(
    db: Database = Depends(get_db),
    user: Optional[AuthUserDTO] = Depends(login_required_optional),
):
    """Strict probe: everything in /health plus reachable model providers."""
    payload = await rag_readiness(db)
    ok = payload.get("status") == "ready"
    return _probe_response(payload, ok, await _is_admin(user, db))


@router.post("/sessions", response_model=SessionDTO)
async def create_session(
    body: CreateSessionDTO,
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
):
    """Start a conversation."""
    _require_chat_enabled()
    row = await sessions.create_session(user.id, body.title, db)
    return _session_dto(row)


@router.get("/sessions")
async def list_sessions(
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
    limit: int = sessions.DEFAULT_PAGE_SIZE,
    offset: int = 0,
):
    """The caller's conversations, most recently active first."""
    _require_chat_enabled()
    rows = await sessions.list_sessions(user.id, limit, offset, db)
    return {"sessions": [_session_dto(row) for row in rows]}


@router.get("/sessions/{session_id}", response_model=SessionTurnsDTO)
async def get_session(
    session_id: int,
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
    limit: int = sessions.MAX_PAGE_SIZE,
):
    """One conversation with its turns; 404 when it is unknown or not yours."""
    _require_chat_enabled()
    try:
        row = await sessions.get_session(session_id, user.id, db)
        turns = await sessions.list_turns(session_id, user.id, db, limit=limit)
    except sessions.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found") from None
    return SessionTurnsDTO(
        session=_session_dto(row), turns=[_turn_dto(turn) for turn in turns]
    )


@router.patch("/sessions/{session_id}", response_model=SessionDTO)
async def rename_session(
    session_id: int,
    body: RenameSessionDTO,
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
):
    """Rename a conversation."""
    _require_chat_enabled()
    try:
        row = await sessions.rename_session(session_id, user.id, body.title, db)
    except sessions.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found") from None
    return _session_dto(row)


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: int,
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
):
    """Delete a conversation and its turns (cascade)."""
    _require_chat_enabled()
    try:
        deleted = await sessions.delete_session(session_id, user.id, db)
    except sessions.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found") from None
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"deleted": True}


@router.get("/sessions/{session_id}/turns", response_model=SessionTurnsDTO)
async def list_turns(
    session_id: int,
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
    limit: int = sessions.MAX_PAGE_SIZE,
):
    """The conversation as turns, oldest first."""
    _require_chat_enabled()
    try:
        session = await sessions.get_session(session_id, user.id, db)
        turns = await sessions.list_turns(session_id, user.id, db, limit=limit)
    except sessions.SessionNotFound:
        raise HTTPException(status_code=404, detail="Session not found") from None
    return SessionTurnsDTO(
        session=_session_dto(session), turns=[_turn_dto(turn) for turn in turns]
    )


@router.post("/sessions/{session_id}/turns/{turn_id}/feedback")
async def turn_feedback(
    session_id: int,
    turn_id: int,
    body: FeedbackDTO,
    user: AuthUserDTO = Depends(login_required),
    db: Database = Depends(get_db),
):
    """Rate one answer (thumbs up/down, optional note); 404 unless it is yours."""
    _require_chat_enabled()
    try:
        await sessions.set_turn_feedback(
            session_id, turn_id, user.id, body.rating, body.comment, db
        )
    except sessions.SessionNotFound:
        raise HTTPException(status_code=404, detail="Turn not found") from None
    return {"saved": True}


async def _append(
    conn: Any,
    session_id: int,
    user_id: int,
    question: str,
    turn: TurnResult,
    client_message_id: Optional[str] = None,
) -> Dict[str, Any]:
    return await sessions.append_turn(
        session_id,
        user_id,
        question,
        turn.answer,
        conn,
        route=turn.route,
        ops=turn.ops,
        project_id=turn.project_id,
        reason=turn.reason,
        citations=turn.citations,
        model=turn.model,
        candidate_count=turn.candidate_count,
        client_message_id=client_message_id,
    )


async def _persist_turn(
    session_id: int,
    user_id: int,
    question: str,
    turn: TurnResult,
    db: Any = None,
    client_message_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Write the turn, on a fresh pooled connection unless ``db`` is given."""
    try:
        if db is None:
            async with _db_connection() as fresh:
                return await _append(
                    fresh,
                    session_id,
                    user_id,
                    question,
                    turn,
                    client_message_id=client_message_id,
                )
        return await _append(
            db,
            session_id,
            user_id,
            question,
            turn,
            client_message_id=client_message_id,
        )
    except Exception:
        logger.exception(f"failed to persist turn for session {session_id}")
        return None


def _frame(event: str, payload: Dict[str, Any]) -> str:
    """One SSE frame; ``message`` is the default event, so it carries no name."""
    if event == "message":
        return f"data: {json.dumps(payload)}\n\n"
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _meta_payload(
    turn: TurnResult, session_id: Optional[int], saved: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    return {
        "session_id": str(session_id) if session_id is not None else None,
        "turn_id": (
            str(saved["id"]) if saved and saved.get("id") is not None else None
        ),
        "route": turn.route,
        "ops": list(turn.ops),
        "project_id": turn.project_id,
        "reason": turn.reason,
        "candidate_count": turn.candidate_count,
        "model": turn.model,
        "degraded": turn.degraded,
        "sources": public_sources(turn.citations),
    }


def _stream_replay(saved: Dict[str, Any]) -> StreamingResponse:
    """Replay a stored turn as one SSE delta, then meta and done."""
    turn = TurnResult(
        answer=str(saved.get("answer") or ""),
        route=str(saved.get("route") or ""),
        ops=tuple(saved.get("ops") or ()),
        project_id=saved.get("project_id"),
        citations=list(saved.get("citations") or []),
        candidate_count=int(saved.get("candidate_count") or 0),
        model=saved.get("model"),
        reason=str(saved.get("reason") or "ok"),
    )

    async def events():
        yield _frame("message", {"delta": turn.answer})
        yield _frame(
            "meta",
            _meta_payload(turn, saved.get("session_id"), saved),
        )
        yield _frame("done", {})

    return StreamingResponse(
        events(), media_type="text/event-stream", headers=_STREAM_HEADERS
    )


async def _answer_turn(
    question: str, user_id: int, history: List[Dict[str, str]]
) -> TurnResult:
    """Route, fetch and answer one turn inside a model slot; may raise ModelBusy.

    The connection covers routing and the evidence fetch only, and is back in
    the pool before the model generates.
    """
    if not history:
        cached = answer_cache.get(question)
        if cached is not None:
            _log_turn(None, cached, time.perf_counter(), None, cache_hit=True)
            return cached
    started = time.perf_counter()
    async with model_slot():
        async with _db_connection() as db:
            prepared = await prepare_turn(
                question, user_id=user_id, db=db, history=history
            )
        turn = await answer_prepared(prepared)
    _log_turn(prepared, turn, started, None)
    if answer_cache.cacheable(turn, history):
        answer_cache.put(question, turn)
    return turn


def _log_turn(
    prepared: Any,
    turn: Optional[TurnResult],
    started: float,
    first_token: Optional[float],
    cache_hit: bool = False,
) -> None:
    """One structured line per turn: stages and timings, never the question."""
    timings = dict(getattr(prepared, "timings", None) or {})
    total_ms = round((time.perf_counter() - started) * 1000, 1)
    first_ms = round((first_token - started) * 1000, 1) if first_token else None
    logger.info(
        "rag_turn route={} reason={} ops={} cache_hit={} router_ms={} "
        "retrieval_ms={} domain_ms={} first_token_ms={} total_ms={} model={}",
        getattr(turn, "route", None),
        getattr(turn, "reason", None),
        ",".join(getattr(turn, "ops", ()) or ()),
        cache_hit,
        timings.get("router_ms"),
        timings.get("retrieval_ms"),
        timings.get("domain_ms"),
        first_ms,
        total_ms,
        getattr(turn, "model", None),
    )


async def _prepare_with_status(
    question: str, user_id: int, history: List[Dict[str, str]], conn: Any
):
    """Run prepare_turn, yielding ("status", frame) while it works and finally
    ("prepared", Prepared). Status frames tell the client what the turn is
    doing before the first answer token (on CPU that can take seconds)."""
    queue: asyncio.Queue = asyncio.Queue()

    async def on_status(stage: str, detail: Dict[str, Any]) -> None:
        await queue.put((stage, detail))

    task = asyncio.ensure_future(
        prepare_turn(
            question, user_id=user_id, db=conn, history=history, on_status=on_status
        )
    )
    try:
        while True:
            getter = asyncio.ensure_future(queue.get())
            done, _ = await asyncio.wait(
                {task, getter}, return_when=asyncio.FIRST_COMPLETED
            )
            if getter in done:
                yield "status", _status_payload(*getter.result())
            else:
                getter.cancel()
            if task in done:
                while not queue.empty():
                    yield "status", _status_payload(*queue.get_nowait())
                yield "prepared", task.result()
                return
    finally:
        if not task.done():
            task.cancel()


def _status_payload(stage: str, detail: Dict[str, Any]) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"stage": stage}
    if detail.get("project_id"):
        payload["project_id"] = detail["project_id"]
    return payload


def _stream_response(
    session_id: Optional[int],
    question: str,
    user_id: int,
    history: List[Dict[str, str]],
    client_message_id: Optional[str] = None,
) -> StreamingResponse:
    """SSE: ``data`` deltas, then ``meta``, then ``done`` (``error`` on failure)."""

    async def events():
        final: Optional[TurnResult] = None
        saved: Optional[Dict[str, Any]] = None
        prepared: Any = None
        started = time.perf_counter()
        first_token: Optional[float] = None
        try:
            cached = answer_cache.get(question) if not history else None
            if cached is not None:
                final = cached
                yield _frame("message", {"delta": cached.answer})
            else:
                async with model_slot():
                    # Hold a connection only while the turn is routed and its
                    # evidence fetched; it is back in the pool before generation.
                    async with _db_connection() as conn:
                        async for kind, value in _prepare_with_status(
                            question, user_id, history, conn
                        ):
                            if kind == "status":
                                yield _frame("status", value)
                            else:
                                prepared = value
                    async for event in stream_prepared(prepared):
                        if isinstance(event, Delta):
                            if first_token is None:
                                first_token = time.perf_counter()
                            yield _frame("message", {"delta": event.text})
                        elif isinstance(event, Finished):
                            final = event.turn
                _log_turn(prepared, final, started, first_token)
                if final is not None and answer_cache.cacheable(final, history):
                    answer_cache.put(question, final)
            if session_id is not None and final is not None and final.reason != "error":
                # A fresh short-lived connection. A failed write is logged and
                # returns None: losing the audit row must not lose the answer.
                saved = await _persist_turn(
                    session_id,
                    user_id,
                    question,
                    final,
                    client_message_id=client_message_id,
                )
        except ModelBusy:
            yield _frame("error", {"error": _BUSY_MESSAGE})
            yield _frame("done", {})
            return
        except Exception:
            logger.exception("turn stream failed")
            yield _frame("error", {"error": "Answer generation failed"})
            yield _frame("done", {})
            return

        if final is None:
            yield _frame("error", {"error": "Answer generation failed"})
            yield _frame("done", {})
            return

        yield _frame("meta", _meta_payload(final, session_id, saved))
        if final.reason == "error":
            yield _frame("error", {"error": "Answer incomplete"})
        yield _frame("done", {})

    return StreamingResponse(
        events(), media_type="text/event-stream", headers=_STREAM_HEADERS
    )


@router.post("/sessions/{session_id}/turns", response_model=None)
async def send_turn(
    session_id: int,
    body: AskTurnDTO,
    user: AuthUserDTO = Depends(login_required),
):
    """Send one turn: answer the question in the context of this session."""
    _require_chat_enabled()
    _require_chat_config()
    question = body.question.strip()
    async with _db_connection() as db:
        try:
            await sessions.get_session(session_id, user.id, db)
            prior = await sessions.list_turns(
                session_id,
                user.id,
                db,
                limit=sessions.MAX_CONTEXT_TURNS,
                newest_first=True,
            )
        except sessions.SessionNotFound:
            raise HTTPException(status_code=404, detail="Session not found") from None

        if body.client_message_id:
            existing = await sessions.get_turn_by_client_id(
                session_id, user.id, body.client_message_id, db
            )
            if existing is not None:
                if body.stream:
                    return _stream_replay(existing)
                return _turn_dto(existing)

        decision = await check_rate_limit(user.id, db)
        if not decision.allowed:
            return _rate_limited(decision)

        history = sessions.history_from_turns(list(reversed(prior)))
        if body.stream:
            return _stream_response(
                session_id,
                question,
                user.id,
                history,
                client_message_id=body.client_message_id,
            )

    try:
        result = await _answer_turn(question, user.id, history)
    except ModelBusy:
        return _busy()

    saved: Optional[Dict[str, Any]] = None
    if result.reason != "error":
        saved = await _persist_turn(
            session_id,
            user.id,
            question,
            result,
            client_message_id=body.client_message_id,
        )

    return _turn_dto(saved) if saved else _from_result(result, question, session_id)


@router.post("/ask", response_model=None)
async def ask(
    body: AskRequest,
    user: AuthUserDTO = Depends(login_required),
):
    """Answer one question with no session and no persistence."""
    _require_chat_enabled()
    _require_chat_config()
    question = body.question.strip()
    async with _db_connection() as db:
        decision = await check_rate_limit(user.id, db)
    if not decision.allowed:
        return _rate_limited(decision)
    history = body.history_dicts()
    if body.stream:
        return _stream_response(None, question, user.id, history)

    try:
        result = await _answer_turn(question, user.id, history)
    except ModelBusy:
        return _busy()
    return _from_result(result, question)
