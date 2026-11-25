from __future__ import annotations

import asyncio

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.models.dtos.user_dto import AuthUserDTO
from backend.services.users.authentication_service import login_required
from chat import api as chat_api
from chat.concurrency import ModelBusy, in_flight, model_slot
from chat.rate_limit import RateLimitDecision


@pytest.fixture
def one_slot(monkeypatch):
    monkeypatch.setenv("RAG_MAX_CONCURRENT_TURNS", "1")
    monkeypatch.setenv("RAG_TURN_QUEUE_SECONDS", "0")


@pytest.mark.asyncio
async def test_waiting_turn_takes_the_freed_slot(monkeypatch) -> None:
    monkeypatch.setenv("RAG_MAX_CONCURRENT_TURNS", "1")
    monkeypatch.setenv("RAG_TURN_QUEUE_SECONDS", "5")
    release = asyncio.Event()
    order = []

    async def first():
        async with model_slot():
            order.append("first in")
            await release.wait()
        order.append("first out")

    async def second():
        async with model_slot():
            order.append("second in")

    first_task = asyncio.create_task(first())
    await asyncio.sleep(0)
    second_task = asyncio.create_task(second())
    await asyncio.sleep(0.05)
    assert order == ["first in"]
    assert in_flight() == 1

    release.set()
    await asyncio.gather(first_task, second_task)
    assert order == ["first in", "first out", "second in"]
    assert in_flight() == 0


@pytest.mark.asyncio
async def test_full_worker_raises_model_busy(one_slot) -> None:
    async with model_slot():
        with pytest.raises(ModelBusy):
            async with model_slot():
                pass
    assert in_flight() == 0


@pytest.mark.asyncio
async def test_slot_is_released_on_error_and_on_cancellation(one_slot) -> None:
    with pytest.raises(RuntimeError):
        async with model_slot():
            raise RuntimeError("generation failed")
    assert in_flight() == 0

    started = asyncio.Event()

    async def hold():
        async with model_slot():
            started.set()
            await asyncio.sleep(10)

    task = asyncio.create_task(hold())
    await started.wait()
    assert in_flight() == 1
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert in_flight() == 0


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
async def test_busy_worker_answers_503_or_an_sse_error(monkeypatch, one_slot) -> None:
    async def fake_rate_limit(user_id, db):
        return RateLimitDecision(allowed=True, retry_after=0, remaining=1)

    async def never_prepare(*args, **kwargs):
        raise AssertionError("a busy turn must not reach the pipeline")

    monkeypatch.setattr(chat_api, "_require_chat_config", lambda: None)
    monkeypatch.setattr(chat_api, "_db_connection", _FakeConnection)
    monkeypatch.setattr(chat_api, "check_rate_limit", fake_rate_limit)
    monkeypatch.setattr(chat_api, "prepare_turn", never_prepare)

    transport = ASGITransport(app=_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        async with model_slot():  # another turn holds the only slot
            plain = await client.post("/rag/ask", json={"question": "q"})
            streamed = await client.post(
                "/rag/ask", json={"question": "q", "stream": True}
            )

    assert plain.status_code == 503
    assert plain.json()["SubCode"] == "RAGBusy"
    assert "Retry-After" in plain.headers
    assert streamed.status_code == 200
    assert "event: error" in streamed.text
    assert "busy" in streamed.text
    assert "event: done" in streamed.text
    assert in_flight() == 0
