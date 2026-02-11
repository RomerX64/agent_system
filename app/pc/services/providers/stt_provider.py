"""
STT Provider — Speech-to-Text with OpenAI Whisper primary + Gemini fallback.
"""
import logging
import os
import httpx
from typing import Optional

logger = logging.getLogger(__name__)

OPENAI = "openai"
GEMINI = "gemini"


def _get_primary_provider() -> str:
    return os.environ.get("PRIMARY_AI_PROVIDER", OPENAI).lower()


async def download_audio(url: str, output_path: str) -> str:
    """Download an audio file from a URL."""
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(url)
        response.raise_for_status()
        with open(output_path, "wb") as f:
            f.write(response.content)
    return output_path


async def _transcribe_openai(file_path: str, language: Optional[str] = None) -> str:
    """Transcribe audio using OpenAI Whisper API."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI()
    with open(file_path, "rb") as audio_file:
        kwargs = {"model": "whisper-1", "file": audio_file}
        if language:
            kwargs["language"] = language

        transcript = await client.audio.transcriptions.create(**kwargs)
    return transcript.text


async def _transcribe_gemini(file_path: str, language: Optional[str] = None) -> str:
    """Transcribe audio using Google Gemini API."""
    import google.generativeai as genai

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not configured")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-2.0-flash")

    # Upload file to Gemini
    audio_file = genai.upload_file(file_path)

    prompt = "Transcribe this audio accurately. Return ONLY the transcription text, nothing else."
    if language:
        prompt += f" The audio is in {language}."

    response = await model.generate_content_async([prompt, audio_file])
    return response.text


async def transcribe_audio(
    file_path: str,
    language: Optional[str] = None,
) -> str:
    """
    Transcribe audio with automatic fallback.

    Args:
        file_path: Path to audio file (mp3, ogg, wav, m4a, webm, etc.)
        language: Optional language hint (e.g., "es", "en")

    Returns:
        Transcribed text
    """
    primary = _get_primary_provider()
    fallback = GEMINI if primary == OPENAI else OPENAI

    transcribers = {
        OPENAI: _transcribe_openai,
        GEMINI: _transcribe_gemini,
    }

    try:
        result = await transcribers[primary](file_path, language)
        logger.info(f"STT ({primary}): transcribed {os.path.basename(file_path)}")
        return result
    except Exception as e:
        logger.warning(f"STT ({primary}) failed: {e}. Trying {fallback}...")
        try:
            result = await transcribers[fallback](file_path, language)
            logger.info(f"STT ({fallback}): transcribed {os.path.basename(file_path)} (fallback)")
            return result
        except Exception as e2:
            logger.error(f"STT fallback ({fallback}) also failed: {e2}")
            raise RuntimeError(f"All STT providers failed. Primary: {e}, Fallback: {e2}")


async def transcribe_from_url(
    audio_url: str,
    language: Optional[str] = None,
    output_dir: str = "data/audio_input",
) -> str:
    """
    Download audio from URL and transcribe.

    Args:
        audio_url: URL of the audio file
        language: Optional language hint
        output_dir: Directory to save downloaded audio

    Returns:
        Transcribed text
    """
    import uuid
    os.makedirs(output_dir, exist_ok=True)

    # Determine extension from URL or default to .ogg
    ext = os.path.splitext(audio_url.split("?")[0])[1] or ".ogg"
    local_path = os.path.join(output_dir, f"{uuid.uuid4()}{ext}")

    await download_audio(audio_url, local_path)

    try:
        return await transcribe_audio(local_path, language)
    finally:
        # Cleanup downloaded file
        try:
            os.remove(local_path)
        except OSError:
            pass
