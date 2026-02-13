from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel

class AgentConfigUpdate(BaseModel):
    system_prompt: Optional[str] = None
    model: Optional[str] = None # gpt-4o, gpt-3.5-turbo
    temperature: Optional[float] = None
    is_active: Optional[bool] = None

class AgentConfigResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    system_prompt: str
    model: str
    temperature: float
    is_active: bool
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True
