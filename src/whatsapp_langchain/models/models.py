
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class SessionInfo(BaseModel):
    """Modelo para informações de sessão."""
    session_id: str
    created_at: datetime
    last_activity: datetime
    message_count: int
    current_phase: Optional[str] = None