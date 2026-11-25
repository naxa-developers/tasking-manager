from __future__ import annotations

import pytest

from backend.services.stats_service import StatsService
from chat.domain.global_stats import (
    get_global_stats_evidence,
    reset_global_stats_cache,
)

STATS = {
    "total_users": 10,
    "total_projects": 4,
    "mappers_online": 1,
    "tasks_mapped": 30,
    "tasks_validated": 20,
    "total_validators": 2,
    "total_organisations": 1,
    "total_campaigns": 1,
    "organisations": [],
    "campaigns": [],
}


@pytest.fixture
def stats_calls(monkeypatch):
    calls = {"n": 0}

    async def fake_stats(db):
        calls["n"] += 1
        return dict(STATS)

    monkeypatch.setattr(StatsService, "get_rag_global_stats", fake_stats)
    return calls


@pytest.mark.asyncio
async def test_global_stats_are_fetched_once_within_the_ttl(
    monkeypatch, stats_calls
) -> None:
    monkeypatch.delenv("RAG_GLOBAL_STATS_CACHE_TTL", raising=False)
    await reset_global_stats_cache()

    first = await get_global_stats_evidence(7, object())
    second = await get_global_stats_evidence(8, object())

    assert stats_calls["n"] == 1
    assert first.status == second.status == "OK"
    assert first.total_projects == second.total_projects == 4


@pytest.mark.asyncio
async def test_zero_ttl_disables_the_cache(monkeypatch, stats_calls) -> None:
    monkeypatch.setenv("RAG_GLOBAL_STATS_CACHE_TTL", "0")
    await reset_global_stats_cache()

    await get_global_stats_evidence(7, object())
    await get_global_stats_evidence(7, object())

    assert stats_calls["n"] == 2


@pytest.mark.asyncio
async def test_a_failed_fetch_is_not_cached(monkeypatch) -> None:
    monkeypatch.delenv("RAG_GLOBAL_STATS_CACHE_TTL", raising=False)
    await reset_global_stats_cache()
    outcomes = [RuntimeError("db down"), dict(STATS)]

    async def flaky_stats(db):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(StatsService, "get_rag_global_stats", flaky_stats)

    assert (await get_global_stats_evidence(7, object())).status == "UNAVAILABLE"
    assert (await get_global_stats_evidence(7, object())).status == "OK"
