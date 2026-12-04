from json import JSONDecodeError

from aiohttp.web import RouteTableDef, json_response
from aiohttp.web_request import Request
from chauff_cmn.logging import logger
from chauff_cmn.models import BestShareEvent
from discord import Client, HTTPException
from pydantic import ValidationError

from server.services import Service


def create_routes(service: Service, client: Client, api_key: str) -> RouteTableDef:
    routes = RouteTableDef()

    @routes.get('/health')
    async def health(_: Request):
        return json_response({"status": client.is_ready() and client.user is not None})

    @routes.post("/best-diff")
    async def best_diff(request: Request):
        if api_key and request.headers.get("X-API-Key") != api_key:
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

    return routes
