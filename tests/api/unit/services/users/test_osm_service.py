import threading
from types import SimpleNamespace

import pytest
import requests

from backend.services.users import osm_service
from backend.services.users.osm_service import OSMService, OSMServiceError
from backend.services.users.user_service import UserService
from tests.backend.helpers.test_helpers import get_canned_osm_user_json_details


def test_get_osm_details_for_user_sets_a_timeout(monkeypatch):
    seen = {}

    def fake_get(url, **kwargs):
        seen.update(kwargs)
        return SimpleNamespace(
            status_code=200, json=lambda: get_canned_osm_user_json_details()
        )

    monkeypatch.setattr(osm_service.requests, "get", fake_get)
    dto = OSMService.get_osm_details_for_user(1)

    assert seen["timeout"] == osm_service.OSM_REQUEST_TIMEOUT_SECONDS
    assert dto.changeset_count == 16


def test_get_osm_details_for_user_reports_a_timeout_as_osm_error(monkeypatch):
    def fake_get(url, **kwargs):
        raise requests.Timeout("OSM is slow")

    monkeypatch.setattr(osm_service.requests, "get", fake_get)
    with pytest.raises(OSMServiceError):
        OSMService.get_osm_details_for_user(1)


@pytest.mark.anyio
async def test_user_service_calls_osm_off_the_event_loop(monkeypatch):
    loop_thread = threading.current_thread()
    seen = {}

    async def fake_user(username, db):
        return SimpleNamespace(id=1)

    def fake_osm_details(user_id):
        seen["thread"] = threading.current_thread()
        return "dto"

    monkeypatch.setattr(UserService, "get_user_by_username", fake_user)
    monkeypatch.setattr(OSMService, "get_osm_details_for_user", fake_osm_details)

    assert await UserService.get_osm_details_for_user("mapper", None) == "dto"
    assert seen["thread"] is not loop_thread


class TestOsmService:
    def test_parse_osm_user_details_raises_error_if_user_not_found(self):
        # Arrange
        osm_response = get_canned_osm_user_json_details()

        # Act & Assert
        with pytest.raises(OSMServiceError):
            OSMService._parse_osm_user_details_response(osm_response, "wont-find")

    def test_parse_osm_user_details_can_parse_valid_osm_response(self):
        # Arrange
        osm_response = get_canned_osm_user_json_details()

        # Act
        dto = OSMService._parse_osm_user_details_response(osm_response, "user")

        # Assert
        assert dto.account_created == "2017-01-23T16:23:22Z"
        assert dto.changeset_count == 16
