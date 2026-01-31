from datetime import datetime
from typing import Optional, Dict, Any, Literal
from pydantic import BaseModel, Field

class IncomingMessage(BaseModel):
    """
    Protocolo Unificado de Mensajería (Generic Ingress).
    Abstrae cualquier canal (WhatsApp, Telegram, Web, etc.) a un formato común
    que el sistema entiende.
    """
    
    # Identificación básica
    message_id: str = Field(..., description="ID único del mensaje en la plataforma origen")
    sender_id: str = Field(..., description="Identificador del usuario (ej: número de teléfono)")
    channel_type: Literal["whatsapp", "gram", "web", "call"] = Field(..., description="Canal de origen")
    
    # Contenido
    content_type: Literal["text", "audio", "image"] = Field("text", description="Tipo de contenido")
    text_body: Optional[str] = Field(None, description="Contenido de texto (si aplica)")
    media_url: Optional[str] = Field(None, description="URL temporal del archivo media (audio/imagen)")
    
    # Metadatos
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Hora del mensaje UTC")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Datos extra (headers, geo, etc.)")

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "wa_123456789",
                "sender_id": "+54911223344",
                "channel_type": "whatsapp",
                "content_type": "text",
                "text_body": "Hola, quiero reservar una mesa",
                "timestamp": "2026-01-30T10:00:00Z"
            }
        }
