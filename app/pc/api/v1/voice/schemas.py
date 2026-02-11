"""
Pydantic schemas for the Voice API.
"""
from typing import Optional
from pydantic import BaseModel, Field


class AudioTranscriptionResponse(BaseModel):
    """Response after transcribing an audio upload."""
    transcription: str
    provider_used: str = ""
    duration_ms: float = 0

    class Config:
        from_attributes = True


class AudioProcessResponse(BaseModel):
    """Full response: transcription + agent response + optional TTS audio."""
    transcription: str
    agent_response: str
    audio_response_url: Optional[str] = None
    audio_file_name: Optional[str] = None
    tts_provider: Optional[str] = None

    class Config:
        from_attributes = True


class StreamConfig(BaseModel):
    """Configuration for WebSocket voice streaming session."""
    user_id: str = Field(..., description="User identifier")
    channel: str = Field(default="call", description="Channel type")
    language: Optional[str] = Field(None, description="Language hint for STT")
    conversation_id: Optional[str] = Field(None, description="Existing conversation ID to resume")
    tts_voice: Optional[str] = Field(None, description="TTS voice override")
