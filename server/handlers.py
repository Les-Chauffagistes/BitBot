from json import JSONDecodeError

from discord import HTTPException
from pydantic import ValidationError

from init import routes, client
from aiohttp.web_request import Request
from aiohttp.web import json_response
from chauff_cmn.models import BestShareEvent

from server.services import Service
from settings import settings
from chauff_cmn.logging import logger


def setup_handlers(service: Service):
    @routes.get('/health')
    async def health(_: Request):
        return json_response({"status": client.is_ready() and client.user is not None})

    @routes.post("/best-diff")
    async def best_diff(request: Request):
        api_key = request.headers.get("X-API-Key")
        if settings.api_key and api_key != settings.api_key:
            logger.error("Invalid API key")
            return json_response({"error": "Invalid API key"}, status = 401)

        try:
            data = await request.json()
            event = BestShareEvent.model_validate(data)
        except (ValidationError, JSONDecodeError) as e:
            logger.error(f"Invalid payload: {e}")
            return json_response({"error": "Invalid payload"}, status = 400)

        try:
            await service.best_share(event)
        except HTTPException as e:
            logger.error(f"Discord error: {e}")
            return json_response({"error": "Discord error"}, status = 502)

        return json_response({"status": "ok"})
