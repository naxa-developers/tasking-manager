from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.models.dtos.user_dto import AuthUserDTO
from backend.services.users.authentication_service import login_required
from chat import api as chat_api
from chat.rate_limit import (
    UNAVAILABLE_RETRY_SECONDS,
    RateLimitDecision,
    check_rate_limit,
)


class _BrokenDb:
    async def fetch_one(self, *args, **kwargs):
        raise RuntimeError("counter store down")


class _CountingDb:
    def __init__(self, count: int) -> None:
        self.count = count

    async def fetch_one(self, *args, **kwargs):
        return {"count": self.count, "retry_after": 42}


@pytest.mark.asyncio
async def test_counter_store_error_refuses_the_turn(monkeypatch) -> None:
    monkeypatch.setenv("RAG_CHAT_RATE_LIMIT", "20")
    decision = await check_rate_limit(7, _BrokenDb())
    assert decision.allowed is False
    assert decision.unavailable is True
    assert decision.retry_after == UNAVAILABLE_RETRY_SECONDS


@pytest.mark.asyncio
async def test_turn_over_the_limit_is_refused(monkeypatch) -> None:
    monkeypatch.setenv("RAG_CHAT_RATE_LIMIT", "20")
    decision = await check_rate_limit(7, _CountingDb(21))
    assert decision.allowed is False
    assert decision.unavailable is False
    assert decision.retry_after == 42


@pytest.mark.asyncio
async def test_turn_within_the_limit_is_allowed(monkeypatch) -> None:
    monkeypatch.setenv("RAG_CHAT_RATE_LIMIT", "20")
    decision = await check_rate_limit(7, _CountingDb(3))
    assert decision.allowed is True
    assert decision.remaining == 17


class _FakeConnection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return None


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(chat_api.router)

    async def fake_user() -> AuthUserDTO:
        return AuthUserDTO(id=7)

    app.dependency_overrides[login_required] = fake_user
    return app


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision, status, sub_code",
    [
        (
            RateLimitDecision(
                allowed=False, retry_after=5, remaining=0, unavailable=True
            ),
            503,
            "RAGUnavailable",
        ),
        (
            RateLimitDecision(allowed=False, retry_after=30, remaining=0),
            429,
            "RAGRateLimited",
        ),
    ],
)
async def test_refused_turn_status(monkeypatch, decision, status, sub_code) -> None:
    async def fake_rate_limit(user_id, db):
        return decision

    monkeypatch.setattr(chat_api, "_require_chat_config", lambda: None)
    monkeypatch.setattr(chat_api, "_db_connection", _FakeConnection)
    monkeypatch.setattr(chat_api, "check_rate_limit", fake_rate_limit)

    transport = ASGITransport(app=_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/rag/ask", json={"question": "q"})

    assert response.status_code == status
    assert response.json()["SubCode"] == sub_code
    assert response.headers["Retry-After"] == str(decision.retry_after)
