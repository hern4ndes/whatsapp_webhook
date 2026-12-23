from pydantic import BaseModel


class TextContent(BaseModel):
    message: str


class IncomingMessage(BaseModel):
    """Mensagem recebida da Z-API. Só os campos que usamos."""

    phone: str
    fromMe: bool = False
    isGroup: bool = False
    isNewsletter: bool = False
    broadcast: bool = False
    text: TextContent | None = None

    @property
    def should_ignore(self) -> bool:
        return self.fromMe or self.isGroup or self.isNewsletter or self.broadcast
