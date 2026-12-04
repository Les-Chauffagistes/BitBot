from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import web
from discord import HTTPException
from aiohttp.test_utils import TestClient, TestServer

from server.handlers import create_routes

API_KEY = "secret"


@pytest.fixture
def payload(event):
    return event.model_dump(mode = "json")


@pytest.fixture
def service():
    service = MagicMock()
    service.best_share = AsyncMock()
    return service


@pytest.fixture
def discord_client():
    client = MagicMock()
    client.is_ready.return_value = True
    client.user = MagicMock()
    return client


async def make_http(service, discord_client, api_key):
    app = web.Application()
    app.add_routes(create_routes(service, discord_client, api_key))
    return TestClient(TestServer(app))


@pytest.fixture
async def http(service, discord_client):
    async with await make_http(service, discord_client, API_KEY) as client:
        yield client


async def test_best_diff_ok(http, service, payload):
    resp = await http.post("/best-diff", json = payload, headers = {"X-API-Key": API_KEY})

    assert resp.status == 200
    assert await resp.json() == {"status": "ok"}
    service.best_share.assert_awaited_once()
    assert service.best_share.await_args.args[0].bestdiff == payload["bestdiff"]


async def test_best_diff_wrong_api_key(http, service, payload):
    resp = await http.post("/best-diff", json = payload, headers = {"X-API-Key": "nope"})

    assert resp.status == 401
    service.best_share.assert_not_awaited()


async def test_best_diff_missing_api_key(http, service, payload):
    resp = await http.post("/best-diff", json = payload)

    assert resp.status == 401
    service.best_share.assert_not_awaited()


async def test_best_diff_invalid_json(http, service):
    resp = await http.post("/best-diff", data = "not json", headers = {"X-API-Key": API_KEY})

    assert resp.status == 400
    service.best_share.assert_not_awaited()


async def test_best_diff_invalid_payload(http, service, payload):
    del payload["bestdiff"]

    resp = await http.post("/best-diff", json = payload, headers = {"X-API-Key": API_KEY})

    assert resp.status == 400
    service.best_share.assert_not_awaited()


async def test_best_diff_no_api_key_configured_accepts_any(service, discord_client, payload):
    async with await make_http(service, discord_client, "") as http:
        resp = await http.post("/best-diff", json = payload)

    assert resp.status == 200


async def test_best_diff_auth_checked_before_payload(http, service):
    resp = await http.post("/best-diff", data = "not json", headers = {"X-API-Key": "nope"})

    assert resp.status == 401


async def test_best_diff_service_value_error_is_not_401(http, service, payload):
    service.best_share.side_effect = ValueError("boom")

    resp = await http.post("/best-diff", json = payload, headers = {"X-API-Key": API_KEY})

    assert resp.status == 500


async def test_best_diff_discord_error_returns_502(http, service, payload):
    service.best_share.side_effect = HTTPException(MagicMock(status = 500, reason = "boom"), "boom")

    resp = await http.post("/best-diff", json = payload, headers = {"X-API-Key": API_KEY})

    assert resp.status == 502


async def test_health_ready(http):
    resp = await http.get("/health")

    assert resp.status == 200
    assert await resp.json() == {"status": True}


async def test_health_not_ready(http, discord_client):
    discord_client.is_ready.return_value = False

    resp = await http.get("/health")

    assert await resp.json() == {"status": False}
