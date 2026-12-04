from prisma import Prisma
from init import client, app
from server.handlers import setup_handlers
from server.services import Service

db = Prisma()
service = Service(db = db, client = client)
setup_handlers(service)


async def _db_lifecycle(_app):
    await db.connect()
    yield
    await db.disconnect()

app.cleanup_ctx.append(_db_lifecycle)
