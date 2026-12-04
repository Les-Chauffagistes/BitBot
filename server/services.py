from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from chauff_cmn.logging import logger
from chauff_cmn.models import BestShareEvent
from chauff_cmn.utils import from_number_to_string, obfuscate_address
from discord import Client, HTTPException, TextChannel
from prisma import Prisma
from prisma.errors import UniqueViolationError

SLOT_ID = "best_diff"
COOLDOWN = timedelta(hours = 1)


def _utcnow() -> datetime:
    """Heure courante tronquée à la milliseconde (précision des TIMESTAMP(3) Postgres)."""
    now = datetime.now(timezone.utc)
    return now.replace(microsecond = now.microsecond // 1000 * 1000)


@dataclass(frozen = True)
class BestDiffConfig:
    channel_id: int
    role_id: int
    fire_fan_emoji: str


class Service:
    def __init__(self, db: Prisma, client: Client, config: BestDiffConfig):
        self.db = db
        self.client = client
        self.config = config

    async def _claim(self, now: datetime) -> tuple[bool, datetime | None]:
        """Réserve le créneau d'envoi en base, de façon atomique.

        Retourne (réservé, date précédente). La réservation est un compare-and-swap :
        on n'écrit `now` que si `sent_at` vaut toujours la valeur lue, donc une seule
        requête concurrente peut l'obtenir. Une erreur base remonte : rien n'est envoyé.
        """
        row = await self.db.best_diff_message.find_unique(where = {"id": SLOT_ID})

        if row is None:
            try:
                await self.db.best_diff_message.create(data = {"id": SLOT_ID, "sent_at": now})
            except UniqueViolationError:
                return False, None
            return True, None

        if now - row.sent_at <= COOLDOWN:
            return False, row.sent_at

        count = await self.db.best_diff_message.update_many(
            where = {"id": SLOT_ID, "sent_at": row.sent_at},
            data = {"sent_at": now},
        )
        return count == 1, row.sent_at

    async def _release(self, now: datetime, previous: datetime | None):
        """Rend le créneau après un échec d'envoi, si on le détient toujours.

        Si ça échoue, on le logue seulement : au pire, plus d'envoi pendant une heure.
        """
        try:
            if previous is None:
                await self.db.best_diff_message.delete_many(where = {"id": SLOT_ID, "sent_at": now})
            else:
                await self.db.best_diff_message.update_many(
                    where = {"id": SLOT_ID, "sent_at": now},
                    data = {"sent_at": previous},
                )
        except Exception as e:
            logger.error(f"Error releasing best diff slot: {e}")

    async def best_share(self, event: BestShareEvent):
        channel = self.client.get_channel(self.config.channel_id)
        if not isinstance(channel, TextChannel):
            logger.error("Channel not found")
            return

        now = _utcnow()
        claimed, previous = await self._claim(now)
        if not claimed:
            return

        try:
            await channel.send(
                f"<@&{self.config.role_id}> - {self.config.fire_fan_emoji} Nouvelle Best diff du mois : "
                f"{from_number_to_string(event.bestdiff)} par {obfuscate_address(event.address)} "
                f"(précédent: {from_number_to_string(event.previsious_bestdiff or 0)})",
                silent = True
            )
        except HTTPException as e:
            logger.error(f"Error sending message: {e}")
            await self._release(now, previous)
            raise
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            await self._release(now, previous)
