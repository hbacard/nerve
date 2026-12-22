"""The models people can pick in the UI: those the OpenAI-compatible server lists, or `NERVE_MODELS`."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import httpx

from nerve.config import Settings

logger = logging.getLogger(__name__)

CACHE_SECONDS = 300.0
"""How long the server's list is kept before asking again."""

REQUEST_TIMEOUT = 5.0


@dataclass(frozen=True)
class ModelList:
    default: str
    """`MODEL_NAME`: used when nobody picks another model."""

    models: list[str]
    """What the UI offers, the default first."""

    source: str
    """Where the list comes from: `server` (`BASE_URL/models`), `settings` (`NERVE_MODELS`) or `default`."""


class ModelCatalog:
    """Lists the models of the configured server, caching the answer for a few minutes.

    If the server can't be reached or has no `/models` endpoint, the UI still offers `MODEL_NAME`.
    """

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self._http_client = http_client
        self._cached: ModelList | None = None
        self._cached_at = 0.0

    async def list(self) -> ModelList:
        default = self.settings.model_name
        allowed = self.settings.allowed_models
        if allowed is not None:
            return ModelList(default=default, models=_default_first(default, allowed), source="settings")

        if self._cached is not None and time.monotonic() - self._cached_at < CACHE_SECONDS:
            return self._cached
        try:
            names = await self._fetch()
            result = ModelList(default=default, models=_default_first(default, names), source="server")
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            logger.warning("Could not list models at %s/models: %s", self.settings.base_url, e)
            # Don't cache a failure for long: the server may just be starting.
            result = ModelList(default=default, models=[default], source="default")
            self._cached, self._cached_at = result, time.monotonic() - CACHE_SECONDS + 30
            return result
        self._cached, self._cached_at = result, time.monotonic()
        return result

    async def is_allowed(self, name: str) -> bool:
        return name in (await self.list()).models

    async def _fetch(self) -> list[str]:
        headers = {"Authorization": f"Bearer {self.settings.api_key.get_secret_value()}"}
        url = f"{self.settings.base_url}/models"
        if self._http_client is not None:
            response = await self._http_client.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        else:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        # OpenAI format: {"object": "list", "data": [{"id": "model-name", ...}, ...]}
        return sorted({str(item["id"]) for item in response.json()["data"]})


def _default_first(default: str, names: list[str]) -> list[str]:
    return [default, *(name for name in names if name != default)]
