import asyncio
import logging
from dataclasses import dataclass, field
from uuid import uuid4

from .agent import AgentClient
from .models import IncomingMessage
from .zapi import ZApiClient, ZApiError

logger = logging.getLogger(__name__)

EXIT_COMMANDS = {"sair", "sair bot", "sair do bot"}


@dataclass
class Session:
    thread_id: str = field(default_factory=lambda: str(uuid4()))
    # Mantém a ordem quando a pessoa manda várias mensagens seguidas
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class ConversationHandler:
    """Decide o que fazer com cada mensagem. As sessões ficam em memória."""

    def __init__(
        self, zapi: ZApiClient, agent: AgentClient, start_keyword: str, welcome_message: str
    ):
        self._zapi = zapi
        self._agent = agent
        self._start_keyword = start_keyword.strip().lower()
        self._welcome_message = welcome_message
        self._sessions: dict[str, Session] = {}

    async def handle(self, message: IncomingMessage) -> None:
        try:
            reply = await self._reply_to(message)
            if reply:
                await self._zapi.send_text(message.phone, reply)
        except ZApiError as error:
            logger.error("Resposta não enviada ao WhatsApp: %s", error)

    async def _reply_to(self, message: IncomingMessage) -> str | None:
        phone = message.phone
        session = self._sessions.get(phone)

        if message.text is None:
            return "Por enquanto só entendo mensagens de texto." if session else None

        text = message.text.message.strip()
        command = text.lower()

        if command in EXIT_COMMANDS:
            if self._sessions.pop(phone, None):
                return "Conversa encerrada. Quando quiser, é só chamar de novo."
            return None

        if self._start_keyword and command == self._start_keyword:
            self._sessions[phone] = Session()
            return self._welcome_message

        if session is None:
            if self._start_keyword:
                return None
            session = self._sessions[phone] = Session()

        try:
            async with session.lock:
                return await self._agent.ask(text, session.thread_id, phone)
        except Exception as error:
            logger.error("O agente não respondeu: %s", type(error).__name__)
            return "Tive um problema para responder agora. Pode tentar de novo?"
