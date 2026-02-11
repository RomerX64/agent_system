"""
TTS Provider — Text-to-Speech with OpenAI primary + Google TTS fallback.
"""
import logging
import os
import uuid
from typing import Optional

logger = logging.getLogger(__name__)

OPENAI = "openai"
GEMINI = "gemini"

AUDIO_OUTPUT_DIR = os.environ.get("AUDIO_OUTPUT_DIR", "data/audio_output")
os.makedirs(AUDIO_OUTPUT_DIR, exist_ok=True)


def _get_primary_provider() -> str:
    return os.environ.get("PRIMARY_AI_PROVIDER", OPENAI).lower()


async def _synthesize_openai(
    text: str,
    model: str = "tts-1",
    voice: str = "alloy",
) -> bytes:
    """Generate speech using OpenAI TTS API."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI()
    response = await client.audio.speech.create(
        model=model,
        voice=voice,
        input=text,
        response_format="mp3",
    )
    return response.content


async def _synthesize_gemini(text: str, **kwargs) -> bytes:
    """Generate speech using Google Gemini TTS."""
    import google.generativeai as genai

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not configured")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-2.0-flash")

    response = await model.generate_content_async(
        f"Convert this text to speech audio: {text}",
        generation_config=genai.GenerationConfig(
            response_mime_type="audio/mp3",
        ),
    )

    # Extract audio bytes from response
    if response.candidates and response.candidates[0].content.parts:
        for part in response.candidates[0].content.parts:
            if hasattr(part, "inline_data") and part.inline_data:
                return part.inline_data.data

    raise RuntimeError("Gemini TTS returned no audio data")


async def synthesize_speech(
    text: str,
    model: Optional[str] = None,
    voice: Optional[str] = None,
    save_to_file: bool = True,
) -> dict:
    """
    Synthesize speech with automatic fallback.

    Args:
        text: Text to convert to speech
        model: TTS model (for OpenAI: tts-1, tts-1-hd)
        voice: Voice name (for OpenAI: alloy, echo, fable, onyx, nova, shimmer)
        save_to_file: If True, saves audio to disk and returns file path

    Returns:
        dict with keys: audio_bytes, file_path (if saved), provider_used
    """
    model = model or os.environ.get("TTS_MODEL", "tts-1")
    voice = voice or os.environ.get("TTS_VOICE", "alloy")
    primary = _get_primary_provider()
    fallback = GEMINI if primary == OPENAI else OPENAI

    audio_bytes = None
    provider_used = primary

    # Try primary
    try:
        if primary == OPENAI:
            audio_bytes = await _synthesize_openai(text, model=model, voice=voice)
        else:
            audio_bytes = await _synthesize_gemini(text)
        logger.info(f"TTS ({primary}): synthesized {len(text)} chars")
    except Exception as e:
        logger.warning(f"TTS ({primary}) failed: {e}. Trying {fallback}...")
        provider_used = fallback
        try:
            if fallback == OPENAI:
                audio_bytes = await _synthesize_openai(text, model=model, voice=voice)
            else:
                audio_bytes = await _synthesize_gemini(text)
            logger.info(f"TTS ({fallback}): synthesized {len(text)} chars (fallback)")
        except Exception as e2:
            logger.error(f"TTS fallback ({fallback}) also failed: {e2}")
            raise RuntimeError(f"All TTS providers failed. Primary: {e}, Fallback: {e2}")

    result = {"audio_bytes": audio_bytes, "provider_used": provider_used}

    if save_to_file and audio_bytes:
        file_name = f"{uuid.uuid4()}.mp3"
        file_path = os.path.join(AUDIO_OUTPUT_DIR, file_name)
        with open(file_path, "wb") as f:
            f.write(audio_bytes)
        result["file_path"] = file_path
        result["file_name"] = file_name

    return result
