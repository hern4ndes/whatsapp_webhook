import re

import httpx

from .config import Settings


class ZApiClient:
    """Envia mensagens e configura o webhook na Z-API."""

    def __init__(self, http: httpx.AsyncClient, settings: Settings):
        self._http = http
        self._base_url = (
            f"{settings.zapi_url}/instances/{settings.zapi_instance_id}"
            f"/token/{settings.zapi_instance_token.get_secret_value()}"
        )
        self._headers = {"client-token": settings.zapi_client_token.get_secret_value()}

    async def send_text(self, phone: str, message: str) -> None:
        await self._request("POST", "send-text", {"phone": phone, "message": to_whatsapp(message)})

    async def set_webhook(self, url: str) -> None:
        await self._request("PUT", "update-webhook-received", {"value": url})

    async def _request(self, method: str, endpoint: str, payload: dict) -> None:
        # A URL contém o token, então o erro do httpx não pode chegar aos logs
        try:
            response = await self._http.request(
                method, f"{self._base_url}/{endpoint}", json=payload, headers=self._headers
            )
        except httpx.HTTPError as error:
            raise ZApiError(f"{endpoint}: {type(error).__name__}") from None
        if response.is_error:
            raise ZApiError(f"{endpoint}: HTTP {response.status_code}")


class ZApiError(Exception):
    """Falha ao falar com a Z-API."""


def to_whatsapp(text: str) -> str:
    """Converte o negrito do Markdown (**x**) para o do WhatsApp (*x*)."""
    return re.sub(r"\*\*(.+?)\*\*", r"*\1*", text)
