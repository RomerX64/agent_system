"""
Audio Service — Orchestrates the full audio message processing pipeline.

Flow: audio input → STT → text processing → TTS → audio output
"""
import logging
import os
from typing import Optional, Dict, Any

from app.pc.services.providers.stt_provider import transcribe_audio, transcribe_from_url
from app.pc.services.providers.tts_provider import synthesize_speech

logger = logging.getLogger(__name__)


class AudioService:
    """
    High-level orchestrator for audio message processing.

    Two modes:
      1. process_audio_message() — For voice notes (WhatsApp, Telegram)
         Downloads audio → STT → returns transcription for LangGraph processing
      2. Full pipeline: transcribe → process → synthesize (used by voice router)
    """

    @staticmethod
    async def transcribe_from_url(audio_url: str, language: Optional[str] = None) -> str:
        """
        Download and transcribe audio from a URL.

        Args:
            audio_url: URL of the audio file
            language: Optional language hint (e.g., "es", "en")

        Returns:
            Transcribed text
        """
        return await transcribe_from_url(audio_url, language)

    @staticmethod
    async def transcribe_from_file(file_path: str, language: Optional[str] = None) -> str:
        """
        Transcribe a local audio file.

        Args:
            file_path: Path to audio file
            language: Optional language hint

        Returns:
            Transcribed text
        """
        return await transcribe_audio(file_path, language)

    @staticmethod
    async def text_to_speech(
        text: str,
        model: Optional[str] = None,
        voice: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Convert text to speech audio.

        Args:
            text: Text to synthesize
            model: TTS model override
            voice: Voice name override

        Returns:
            dict with audio_bytes, file_path, file_name, provider_used
        """
        return await synthesize_speech(text, model=model, voice=voice)

    @staticmethod
    async def process_audio_message(
        audio_url: str,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process an incoming audio message (WhatsApp/Telegram voice note).

        1. Download and transcribe the audio
        2. Return transcription for LangGraph processing

        The response TTS is handled separately after LangGraph processes the text.

        Args:
            audio_url: URL of the incoming audio
            language: Optional language hint

        Returns:
            dict with transcription and metadata
        """
        transcription = await transcribe_from_url(audio_url, language)

        return {
            "transcription": transcription,
            "audio_url": audio_url,
            "language": language,
        }

    @staticmethod
    async def generate_audio_response(
        response_text: str,
        model: Optional[str] = None,
        voice: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate audio from the agent's text response.

        Args:
            response_text: Agent's response text
            model: TTS model
            voice: TTS voice

        Returns:
            dict with audio_bytes, file_path, file_name, provider_used
        """
        return await synthesize_speech(
            response_text,
            model=model,
            voice=voice,
            save_to_file=True,
        )
