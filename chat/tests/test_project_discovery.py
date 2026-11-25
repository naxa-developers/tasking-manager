from __future__ import annotations

import datetime

from chat.domain.project_discovery import _build_search_dto


def test_expiring_soon_excludes_projects_already_past_due() -> None:
    today = datetime.date.today()
    search = _build_search_dto({"expiring_days": "7"}, None, None)

    assert search.due_date_gte == today.isoformat()
    assert search.due_date_lte == (today + datetime.timedelta(days=7)).isoformat()
    assert (search.order_by, search.order_by_type) == ("due_date", "ASC")


def test_no_expiry_filter_leaves_due_dates_open() -> None:
    search = _build_search_dto({"country": "Nepal"}, "Nepal", None)

    assert search.due_date_gte is None
    assert search.due_date_lte is None
