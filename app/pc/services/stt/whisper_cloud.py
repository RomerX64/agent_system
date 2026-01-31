from app.pc.interfaces.stt_strategy import STTStrategy
import structlog

logger = structlog.get_logger()

class WhisperCloud(STTStrategy):
    """
    Implementación usando la API de OpenAI (Whisper-1).
    """
    def __init__(self, api_key: str):
        self.api_key = api_key
        # self.client = AsyncOpenAI(api_key=api_key) # TODO: Configurar cliente real

    async def transcribe(self, audio_url: str) -> str:
        """
        Simulación de llamada a OpenAI Whisper por ahora.
        """
        logger.info("stt.cloud.transcribing", url=audio_url)
        # TODO: Implementar descarga de audio y llamada real a API
        return "[TRANSCRIPTION MOCK] Texto transcrito desde OpenAI Cloud"
