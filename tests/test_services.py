from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from discord import HTTPException, TextChannel
from chauff_cmn.utils import obfuscate_address
from prisma.errors import UniqueViolationError

import server.services as services
from server.services import SLOT_ID, Service
from settings import settings

NOW = datetime(2026, 12, 4, 12, 0, 0, 123000, tzinfo = timezone.utc)


def row(minutes_ago: float):
    return SimpleNamespace(id = SLOT_ID, sent_at = NOW - timedelta(minutes = minutes_ago))


@pytest.fixture(autouse = True)
def frozen_now(monkeypatch):
    monkeypatch.setattr(services, "_utcnow", lambda: NOW)


@pytest.fixture
def channel():
    channel = MagicMock(spec = TextChannel)
    channel.send = AsyncMock()
    return channel


@pytest.fixture
def db():
    db = MagicMock()
    table = db.best_diff_message
    table.find_unique = AsyncMock(return_value = row(120))
    table.update_many = AsyncMock(return_value = 1)
    table.create = AsyncMock()
    table.delete_many = AsyncMock(return_value = 1)
    return db


@pytest.fixture
def client(channel):
    client = MagicMock()
    client.get_channel.return_value = channel
    return client


@pytest.fixture
def service(db, client, monkeypatch):
    monkeypatch.setattr(settings, "best_diff_channel_id", 111)
    monkeypatch.setattr(settings, "chauffagistes_role_id", 222)
    monkeypatch.setattr(settings, "fire_fan_emoji", ":fire_fan:")
    return Service(db = db, client = client)


def http_error():
    return HTTPException(MagicMock(status = 500, reason = "boom"), "boom")


# --- _utcnow -----------------------------------------------------------------

def test_utcnow_is_aware_and_truncated_to_milliseconds(monkeypatch):
    monkeypatch.undo()  # annule frozen_now
    now = services._utcnow()

    assert now.tzinfo is not None
    assert now.microsecond % 1000 == 0


# --- Message -----------------------------------------------------------------

class TestMessage:
    async def test_content(self, service, client, channel, event):
        await service.best_share(event)

        client.get_channel.assert_called_once_with(111)
        channel.send.assert_awaited_once()
        content = channel.send.await_args.args[0]
        assert content.startswith("<@&222> - :fire_fan: Nouvelle Best diff du mois : ")
        assert obfuscate_address(event.address) in content
        assert "\n" not in content
        assert channel.send.await_args.kwargs == {"silent": True}

    async def test_previous_bestdiff_none(self, service, channel, event):
        event.previsious_bestdiff = None

        await service.best_share(event)

        channel.send.assert_awaited_once()

    async def test_channel_not_found_does_not_touch_db(self, service, client, db, event):
        client.get_channel.return_value = None

        await service.best_share(event)

        db.best_diff_message.find_unique.assert_not_awaited()
        db.best_diff_message.update_many.assert_not_awaited()

    async def test_channel_is_not_a_text_channel(self, service, client, db, event):
        client.get_channel.return_value = MagicMock()  # ex: VoiceChannel

        await service.best_share(event)

        db.best_diff_message.update_many.assert_not_awaited()


# --- Réservation du créneau --------------------------------------------------

class TestClaim:
    async def test_claims_with_compare_and_swap_before_sending(self, service, db, channel, event):
        calls = []
        db.best_diff_message.update_many.side_effect = lambda **kw: calls.append("claim") or 1
        channel.send.side_effect = lambda *a, **kw: calls.append("send")

        await service.best_share(event)

        assert calls == ["claim", "send"]
        db.best_diff_message.update_many.assert_awaited_once_with(
            where = {"id": SLOT_ID, "sent_at": row(120).sent_at},
            data = {"sent_at": NOW},
        )

    async def test_recent_send_is_skipped(self, service, db, channel, event):
        db.best_diff_message.find_unique.return_value = row(30)

        await service.best_share(event)

        db.best_diff_message.update_many.assert_not_awaited()
        channel.send.assert_not_awaited()

    async def test_exactly_one_hour_is_skipped(self, service, db, channel, event):
        db.best_diff_message.find_unique.return_value = row(60)

        await service.best_share(event)

        channel.send.assert_not_awaited()

    async def test_lost_race_is_skipped(self, service, db, channel, event):
        db.best_diff_message.update_many.return_value = 0  # une autre requête a réservé avant

        await service.best_share(event)

        channel.send.assert_not_awaited()

    async def test_missing_row_is_created(self, service, db, channel, event):
        db.best_diff_message.find_unique.return_value = None

        await service.best_share(event)

        db.best_diff_message.create.assert_awaited_once_with(data = {"id": SLOT_ID, "sent_at": NOW})
        channel.send.assert_awaited_once()

    async def test_missing_row_created_concurrently_is_skipped(self, service, db, channel, event):
        db.best_diff_message.find_unique.return_value = None
        db.best_diff_message.create.side_effect = UniqueViolationError(MagicMock())

        await service.best_share(event)

        channel.send.assert_not_awaited()

    @pytest.mark.parametrize("failing", ["find_unique", "update_many"])
    async def test_db_failure_prevents_sending(self, service, db, channel, event, failing):
        getattr(db.best_diff_message, failing).side_effect = RuntimeError("db down")

        with pytest.raises(RuntimeError, match = "db down"):
            await service.best_share(event)

        channel.send.assert_not_awaited()


# --- Libération du créneau après un échec d'envoi ----------------------------

class TestRelease:
    async def test_http_exception_releases_and_is_reraised(self, service, db, channel, event):
        channel.send.side_effect = http_error()

        with pytest.raises(HTTPException):
            await service.best_share(event)

        db.best_diff_message.update_many.assert_awaited_with(
            where = {"id": SLOT_ID, "sent_at": NOW},
            data = {"sent_at": row(120).sent_at},
        )

    async def test_other_exception_releases_and_is_swallowed(self, service, db, channel, event):
        channel.send.side_effect = RuntimeError("boom")

        await service.best_share(event)

        assert db.best_diff_message.update_many.await_count == 2  # réservation + libération

    async def test_release_of_created_row_deletes_it(self, service, db, channel, event):
        db.best_diff_message.find_unique.return_value = None
        channel.send.side_effect = RuntimeError("boom")

        await service.best_share(event)

        db.best_diff_message.delete_many.assert_awaited_once_with(where = {"id": SLOT_ID, "sent_at": NOW})

    async def test_release_failure_keeps_original_error(self, service, db, channel, event):
        channel.send.side_effect = http_error()
        db.best_diff_message.update_many.side_effect = [1, RuntimeError("db down")]

        with pytest.raises(HTTPException):
            await service.best_share(event)
