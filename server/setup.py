from aiohttp.web import Application
from discord import Client
from prisma import Prisma

from server.handlers import create_routes
from server.services import BestDiffConfig, Service
from settings import Settings


def setup_server(app: Application, client: Client, settings: Settings):
    """Câble le serveur HTTP : seul endroit du package qui lit la configuration."""
    db = Prisma()
    service = Service(
        db = db,
        client = client,
        config = BestDiffConfig(
            channel_id = settings.best_diff_channel_id,
            role_id = settings.chauffagistes_role_id,
            fire_fan_emoji = settings.fire_fan_emoji,
        ),
    )
    app.add_routes(create_routes(service, client, settings.api_key))

    async def db_lifecycle(_app: Application):
        await db.connect()
        yield
        await db.disconnect()

    app.cleanup_ctx.append(db_lifecycle)
