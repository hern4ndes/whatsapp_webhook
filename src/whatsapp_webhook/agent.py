import httpx

from .config import Settings


class AgentClient:
    """Conversa com um agente publicado no agent-service-toolkit."""

    def __init__(self, http: httpx.AsyncClient, settings: Settings):
        self._http = http
        self._url = f"{settings.agent_url.rstrip('/')}/{settings.agent_id}/invoke"
        self._timeout = settings.agent_timeout
        secret = settings.agent_auth_secret.get_secret_value()
        self._headers = {"Authorization": f"Bearer {secret}"} if secret else {}

    async def ask(self, message: str, thread_id: str, phone: str) -> str:
        response = await self._http.post(
            self._url,
            json={
                "message": message,
                "thread_id": thread_id,
                "agent_config": {"phone_number": phone},
            },
            headers=self._headers,
            timeout=self._timeout,
        )
        response.raise_for_status()
        return response.json()["content"]
