from app.pc.interfaces.stt_strategy import STTStrategy
import structlog
import asyncio

logger = structlog.get_logger()

class WhisperLocal(STTStrategy):
    """
    Implementación Local (o Mock) para desarrollo/privacidad.
    """
    async def transcribe(self, audio_url: str) -> str:
        logger.info("stt.local.transcribing", url=audio_url)
        await asyncio.sleep(1) # Simular procesamiento
        return f"[LOCAL STT] Transcripción simulada del archivo: {audio_url}"
