import asyncio
import logging
import time

import stripe

from .zapi import ZApiClient

logger = logging.getLogger(__name__)

PAID_EVENTS = ["checkout.session.completed", "checkout.session.async_payment_succeeded"]
STARTUP_LOOKBACK = 600  # ao iniciar, busca também os últimos 10 minutos
OVERLAP = 60  # cobre eventos que chegam atrasados à API


class PaymentMonitor:
    """Consulta o Stripe e avisa no WhatsApp quando um pagamento é confirmado.

    O link de pagamento precisa ter `phone_number` nos metadados.
    """

    def __init__(self, zapi: ZApiClient, api_key: str, poll_seconds: float):
        self._zapi = zapi
        self._api_key = api_key
        self._poll_seconds = poll_seconds
        self._since = int(time.time()) - STARTUP_LOOKBACK
        self._notified: set[str] = set()

    async def run(self) -> None:
        while True:
            try:
                await self.check()
            except Exception as error:
                # O período não avança, então a próxima consulta tenta de novo
                logger.error("Falha ao verificar pagamentos: %s", type(error).__name__)
            await asyncio.sleep(self._poll_seconds)

    async def check(self) -> None:
        started_at = int(time.time())
        failure: Exception | None = None

        for session in await asyncio.to_thread(self._paid_sessions):
            if session.id in self._notified:
                continue
            try:
                await self._notify(session)
                self._notified.add(session.id)
            except Exception as error:
                failure = error

        if failure:
            raise failure
        self._since = started_at

    async def _notify(self, session) -> None:
        phone, product = await asyncio.to_thread(self._payment_details, session)
        if not phone:
            logger.warning("Pagamento %s sem phone_number nos metadados", session.id)
            return
        amount = format_amount(session.amount_total, session.currency)
        await self._zapi.send_text(
            phone, f"🎉 *Pagamento confirmado!*\n\n📦 {product}\n💰 {amount}"
        )

    def _paid_sessions(self) -> list:
        events = stripe.Event.list(
            api_key=self._api_key,
            types=PAID_EVENTS,
            created={"gte": self._since - OVERLAP},
            limit=100,
        )
        sessions = [event.data.object for event in events.auto_paging_iter()]
        return [session for session in sessions if session.payment_status == "paid"]

    def _payment_details(self, session) -> tuple[str | None, str]:
        phone = (session.metadata or {}).get("phone_number")
        if not phone and session.payment_link:
            link = stripe.PaymentLink.retrieve(session.payment_link, api_key=self._api_key)
            phone = link.metadata.get("phone_number")
        items = stripe.checkout.Session.list_line_items(session.id, api_key=self._api_key).data
        return phone, items[0].description if items else "Produto"


def format_amount(cents: int, currency: str) -> str:
    value = f"{cents / 100:,.2f}"
    if currency.lower() != "brl":
        return f"{currency.upper()} {value}"
    return "R$ " + value.translate(str.maketrans(",.", ".,"))
