from pydantic import BaseModel
from typing import Optional, List, Any, Dict


class ResponseMetadata(BaseModel):
    finish_reason: Optional[str] = None
    model_name: Optional[str] = None
    system_fingerprint: Optional[str] = None
    service_tier: Optional[str] = None


class AIResponse(BaseModel):
    type: str
    content: str
    tool_calls: List[Any]
    tool_call_id: Optional[str]
    run_id: str
    response_metadata: ResponseMetadata
    custom_data: Dict[str, Any]
