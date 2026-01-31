from abc import ABC, abstractmethod

class STTStrategy(ABC):
    """
    Interfaz abstracta para servicios de Speech-to-Text.
    Permite intercambiar entre Whisper OpenAI (Cloud) y Whisper Local/Llama.cpp sin cambiar el core.
    """
    
    @abstractmethod
    async def transcribe(self, audio_url: str) -> str:
        """
        Descarga (o recibe) el audio y retorna la transcripción.
        
        Args:
            audio_url: URL o path del archivo de audio.
            
        Returns:
            str: Texto transcrito.
        """
        pass
