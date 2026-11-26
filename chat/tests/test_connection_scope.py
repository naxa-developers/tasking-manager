"""The turn routes must not hold a pooled DB connection while the model runs."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.models.dtos.user_dto import AuthUserDTO
from backend.services.users.authentication_service import login_required
from chat import api as chat_api
from chat.pipeline import Delta, Finished, Prepared, Turn
from chat.rate_limit import RateLimitDecision


class _Pool:
    """Counts the connections checked out through ``_db_connection()``."""

    def __init__(self) -> None:
        self.held = 0

    def __call__(self) -> "_Connection":
        return _Connection(self)


class _Connection:
    def __init__(self, pool: _Pool) -> None:
        self.pool = pool

    async def __aenter__(self):
        self.pool.held += 1
        return self

    async def __aexit__(self, *exc_info):
        self.pool.held -= 1


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(chat_api.router)

    async def fake_user() -> AuthUserDTO:
        return AuthUserDTO(id=7)

    app.dependency_overrides[login_required] = fake_user
    return app


def _patch(monkeypatch, pool: _Pool, seen: dict) -> None:
    async def fake_get_session(*args, **kwargs):
        return {"id": 5}

    async def fake_list_turns(*args, **kwargs):
        return []

    async def fake_rate_limit(user_id, db):
        return RateLimitDecision(allowed=True, retry_after=0, remaining=1)

    async def fake_prepare(question, *, user_id=None, db=None, history=None, **_):
        seen["prepare"] = pool.held
        return Prepared(question=question, route="KB")

    async def fake_answer(prepared, *, generator=None):
        seen["generate"] = pool.held
        return Turn(answer="an answer", route="KB")

    async def fake_stream(prepared, *, generator=None):
        seen["generate"] = pool.held
        yield Delta("an answer")
        yield Finished(Turn(answer="an answer", route="KB"))

    async def fake_append(*args, **kwargs):
        seen["persist"] = pool.held
        return {"id": 11, "session_id": 5, "question": "q", "answer": "an answer"}

    monkeypatch.setattr(chat_api, "_db_connection", pool)
    monkeypatch.setattr(chat_api, "_require_chat_config", lambda: None)
    monkeypatch.setattr(chat_api, "check_rate_limit", fake_rate_limit)
    monkeypatch.setattr(chat_api, "prepare_turn", fake_prepare)
    monkeypatch.setattr(chat_api, "answer_prepared", fake_answer)
    monkeypatch.setattr(chat_api, "stream_prepared", fake_stream)
    monkeypatch.setattr(chat_api.sessions, "get_session", fake_get_session)
    monkeypatch.setattr(chat_api.sessions, "list_turns", fake_list_turns)
    monkeypatch.setattr(chat_api.sessions, "append_turn", fake_append)


@pytest.mark.anyio
@pytest.mark.parametrize("stream", [False, True])
async def test_session_turn_releases_the_connection_before_generation(
    monkeypatch, stream
) -> None:
    pool, seen = _Pool(), {}
    _patch(monkeypatch, pool, seen)

    transport = ASGITransport(app=_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/rag/sessions/5/turns", json={"question": "q", "stream": stream}
        )

    assert response.status_code == 200
    assert "an answer" in response.text
    assert seen == {"prepare": 1, "generate": 0, "persist": 1}
    assert pool.held == 0


@pytest.mark.anyio
@pytest.mark.parametrize("stream", [False, True])
async def test_ask_releases_the_connection_before_generation(
    monkeypatch, stream
) -> None:
    pool, seen = _Pool(), {}
    _patch(monkeypatch, pool, seen)

    transport = ASGITransport(app=_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/rag/ask", json={"question": "q", "stream": stream}
        )

    assert response.status_code == 200
    assert "an answer" in response.text
    assert seen == {"prepare": 1, "generate": 0}
    assert pool.held == 0
