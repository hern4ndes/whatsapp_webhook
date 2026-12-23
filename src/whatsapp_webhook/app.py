import asyncio
import logging
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import BackgroundTasks, FastAPI

from .agent import AgentClient
from .config import Settings
from .conversation import ConversationHandler
from .models import IncomingMessage
from .payments import PaymentMonitor
from .zapi import ZApiClient

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    logging.basicConfig(level=logging.INFO)
    # O httpx registra a URL completa, que inclui o token da Z-API
    logging.getLogger("httpx").setLevel(logging.WARNING)

    http = httpx.AsyncClient(timeout=15)
    zapi = ZApiClient(http, settings)
    conversation = ConversationHandler(
        zapi, AgentClient(http, settings), settings.start_keyword, settings.welcome_message
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with http:
            await zapi.set_webhook(settings.public_url + settings.webhook_path)
            logger.info("Webhook configurado na Z-API")

            monitor = None
            stripe_key = settings.stripe_api_key.get_secret_value()
            if stripe_key:
                payments = PaymentMonitor(zapi, stripe_key, settings.payment_poll_seconds)
                monitor = asyncio.create_task(payments.run())
                logger.info("Aviso de pagamento ligado")
            yield
            if monitor:
                monitor.cancel()
                with suppress(asyncio.CancelledError):
                    await monitor

    app = FastAPI(title="WhatsApp Agent Webhook", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(settings.webhook_path)
    async def receive(message: IncomingMessage, background: BackgroundTasks) -> dict[str, str]:
        # Responde logo à Z-API e conversa com o agente em segundo plano
        if not message.should_ignore:
            background.add_task(conversation.handle, message)
        return {"status": "ok"}

    return app
