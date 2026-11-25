from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.services.interests_service import InterestService
from chat.domain.user_interests import get_user_interests_evidence


@pytest.mark.asyncio
async def test_lists_the_asker_s_own_interests(monkeypatch) -> None:
    seen = {}

    async def fake_rates(user_id, db):
        return SimpleNamespace(rates=[SimpleNamespace(name="Health", rate=0.5)])

    async def fake_user_interests(user_id, db):
        seen["user_id"] = user_id
        return SimpleNamespace(interests=[SimpleNamespace(id=1, name="Disasters")])

    async def catalogue(db):
        raise AssertionError("the site-wide catalogue is not the user's interests")

    monkeypatch.setattr(InterestService, "compute_contributions_rate", fake_rates)
    monkeypatch.setattr(InterestService, "get_user_interests", fake_user_interests)
    monkeypatch.setattr(InterestService, "get_all_interests", catalogue)

    evidence = await get_user_interests_evidence(7, object())

    assert seen["user_id"] == 7
    assert evidence.status == "OK"
    assert evidence.interests == ("Disasters",)
    assert evidence.interests_total == 1
    body = "\n".join(evidence._body_lines())
    assert "selected_interests (complete list, 1 items):" in body
    assert "1. Disasters" in body


@pytest.mark.asyncio
async def test_user_without_selected_interests_says_none(monkeypatch) -> None:
    async def fake_rates(user_id, db):
        return SimpleNamespace(rates=[])

    async def fake_user_interests(user_id, db):
        return SimpleNamespace(interests=[])

    monkeypatch.setattr(InterestService, "compute_contributions_rate", fake_rates)
    monkeypatch.setattr(InterestService, "get_user_interests", fake_user_interests)

    evidence = await get_user_interests_evidence(7, object())

    assert evidence.interests_total == 0
    assert "selected_interests: none" in evidence._body_lines()
