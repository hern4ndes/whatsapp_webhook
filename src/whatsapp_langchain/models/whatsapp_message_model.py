from typing import Optional
from pydantic import BaseModel

class TextMessage(BaseModel):
    message: str

class WhatsAppMessage(BaseModel):
    isStatusReply: bool
    chatLid: str
    connectedPhone: str
    waitingMessage: bool
    isEdit: bool
    isGroup: bool
    isNewsletter: bool
    instanceId: str
    messageId: str
    phone: str
    fromMe: bool
    momment: int
    status: str
    chatName: str
    senderPhoto: Optional[str]
    senderName: str
    photo: Optional[str]
    broadcast: bool
    participantLid: Optional[str]
    forwarded: bool
    type: str
    fromApi: bool
    text: TextMessage
