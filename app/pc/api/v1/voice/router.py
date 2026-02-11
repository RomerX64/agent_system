"""
Voice REST + WebSocket API Router.

Endpoints:
    POST /voice/upload  — Upload audio file, transcribe, process, return text + audio response
    WS   /voice/stream  — Bidirectional streaming for phone calls
"""
import os
import uuid
import time
import json
import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Form, WebSocket, WebSocketDisconnect, Depends
from app.pc.services.security.rate_limiter import get_rate_limit
from arq.connections import ArqRedis

from app.pc.infrastructure.config import settings
from app.pc.services.audio.audio_service import AudioService
from app.pc.services.providers.stt_provider import transcribe_audio
from app.pc.services.providers.tts_provider import synthesize_speech
from app.pc.services.queue.producer import get_queue_pool
from app.pc.api.v1.voice.schemas import AudioProcessResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["Voice"])

UPLOAD_DIR = os.environ.get("AUDIO_OUTPUT_DIR", "data/audio_input")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".webm", ".flac", ".aac", ".opus"}


# =============================================================================
# UPLOAD ENDPOINT — Voice notes (WhatsApp / Telegram style)
# =============================================================================

@router.post("/upload", response_model=AudioProcessResponse, status_code=200, dependencies=[Depends(get_rate_limit(times=10, seconds=60))])
async def upload_audio(
    file: UploadFile = File(..., description="Audio file (mp3, ogg, wav, m4a, webm, flac)"),
    user_id: str = Form(..., description="User identifier"),
    channel: str = Form(default="whatsapp", description="Channel: whatsapp, telegram, web"),
    language: Optional[str] = Form(default=None, description="Language hint (es, en, etc.)"),
    conversation_id: Optional[str] = Form(default=None, description="Existing conversation ID"),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """
    Upload an audio file for processing.

    1. Saves audio to disk
    2. Transcribes with STT (OpenAI Whisper → Gemini fallback)
    3. Enqueues text for LangGraph processing
    4. Generates TTS audio response
    5. Returns transcription + agent response + audio URL
    """
    # Validate file extension
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            400,
            f"Unsupported audio format '{ext}'. Allowed: {', '.join(ALLOWED_AUDIO_EXTENSIONS)}"
        )

    # Save uploaded file
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    try:
        # 1. Transcribe
        start = time.time()
        transcription = await transcribe_audio(file_path, language)
        stt_duration = time.time() - start
        logger.info(f"Voice upload: STT completed in {stt_duration:.2f}s — {len(transcription)} chars")

        # 2. Enqueue for LangGraph processing
        message_id = f"voice_{file_id}"
        payload = {
            "message_id": message_id,
            "sender_id": user_id,
            "channel_type": channel,
            "content_type": "text",  # Already transcribed
            "text_body": transcription,
            "timestamp": None,
            "metadata": {
                "original_content_type": "audio",
                "audio_file": file_path,
                "language": language,
                "conversation_id": conversation_id,
            },
        }

        # Process synchronously via direct import for immediate response
        from app.pc.workers.processing import process_message
        result = await process_message({}, payload)
        agent_response = result.get("response", "I apologize, I couldn't process your request.")

        # 3. Generate TTS response
        tts_result = await synthesize_speech(agent_response, save_to_file=True)

        audio_url = f"/static/audio/{tts_result.get('file_name', '')}" if tts_result.get("file_name") else None

        return AudioProcessResponse(
            transcription=transcription,
            agent_response=agent_response,
            audio_response_url=audio_url,
            audio_file_name=tts_result.get("file_name"),
            tts_provider=tts_result.get("provider_used"),
        )

    except Exception as e:
        logger.error(f"Voice upload processing failed: {e}", exc_info=True)
        raise HTTPException(500, f"Audio processing failed: {str(e)}")

    finally:
        # Cleanup input file
        try:
            os.remove(file_path)
        except OSError:
            pass


# =============================================================================
# WEBSOCKET STREAMING — Phone calls (bidirectional)
# =============================================================================

@router.websocket("/stream")
async def voice_stream(ws: WebSocket):
    """
    Bidirectional audio streaming for phone calls.

    Protocol:
    1. Client sends JSON config: {"user_id": "...", "language": "es", ...}
    2. Client sends binary audio chunks (raw PCM or encoded)
    3. Server sends back JSON with transcription + text response
    4. Server sends binary audio response chunks

    Message types from server:
    - {"type": "transcription", "text": "..."} — STT result
    - {"type": "response", "text": "...", "audio_follows": true} — Agent response
    - {"type": "error", "message": "..."} — Error
    - Binary data — TTS audio chunks (MP3)
    """
    await ws.accept()

    config = None
    audio_buffer = bytearray()
    BUFFER_THRESHOLD = 32000  # ~2 seconds of 16kHz mono audio

    try:
        # 1. Receive config
        config_raw = await asyncio.wait_for(ws.receive_text(), timeout=10)
        config = json.loads(config_raw)
        user_id = config.get("user_id", "unknown")
        language = config.get("language")
        conversation_id = config.get("conversation_id", str(uuid.uuid4()))

        await ws.send_json({
            "type": "ready",
            "message": "Voice stream ready. Send audio chunks.",
            "conversation_id": conversation_id,
        })

        logger.info(f"Voice stream opened: user={user_id}, lang={language}")

        # 2. Main loop — receive audio, process, respond
        while True:
            try:
                message = await asyncio.wait_for(ws.receive(), timeout=30)
            except asyncio.TimeoutError:
                # Send keepalive
                await ws.send_json({"type": "keepalive"})
                continue

            if "bytes" in message:
                # Audio chunk received
                audio_buffer.extend(message["bytes"])

                # Process when buffer reaches threshold
                if len(audio_buffer) >= BUFFER_THRESHOLD:
                    await _process_audio_stream(
                        ws, audio_buffer, user_id, language, conversation_id
                    )
                    audio_buffer = bytearray()

            elif "text" in message:
                data = json.loads(message["text"])

                if data.get("type") == "flush":
                    # Process remaining buffer
                    if audio_buffer:
                        await _process_audio_stream(
                            ws, audio_buffer, user_id, language, conversation_id
                        )
                        audio_buffer = bytearray()

                elif data.get("type") == "end":
                    # Process final buffer and close
                    if audio_buffer:
                        await _process_audio_stream(
                            ws, audio_buffer, user_id, language, conversation_id
                        )
                    await ws.send_json({"type": "session_end"})
                    break

                elif data.get("type") == "text":
                    # Direct text input (hybrid mode)
                    text = data.get("text", "")
                    if text:
                        await _process_text_stream(
                            ws, text, user_id, conversation_id
                        )

    except WebSocketDisconnect:
        logger.info(f"Voice stream disconnected: user={config.get('user_id', 'unknown') if config else 'unknown'}")
    except Exception as e:
        logger.error(f"Voice stream error: {e}", exc_info=True)
        try:
            await ws.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        try:
            await ws.close()
        except Exception:
            pass


async def _process_audio_stream(
    ws: WebSocket,
    audio_data: bytearray,
    user_id: str,
    language: Optional[str],
    conversation_id: str,
):
    """Process a chunk of buffered audio and send back response."""
    # Save to temp file
    temp_path = os.path.join(UPLOAD_DIR, f"stream_{uuid.uuid4()}.wav")
    try:
        with open(temp_path, "wb") as f:
            f.write(bytes(audio_data))

        # STT
        transcription = await transcribe_audio(temp_path, language)
        await ws.send_json({"type": "transcription", "text": transcription})

        if not transcription.strip():
            return

        # Process through LangGraph
        await _process_text_stream(ws, transcription, user_id, conversation_id)

    except Exception as e:
        await ws.send_json({"type": "error", "message": f"Processing failed: {str(e)}"})
    finally:
        try:
            os.remove(temp_path)
        except OSError:
            pass


async def _process_text_stream(
    ws: WebSocket,
    text: str,
    user_id: str,
    conversation_id: str,
):
    """Process text through LangGraph and return audio response."""
    try:
        payload = {
            "message_id": f"stream_{uuid.uuid4()}",
            "sender_id": user_id,
            "channel_type": "call",
            "content_type": "text",
            "text_body": text,
            "timestamp": None,
            "metadata": {"conversation_id": conversation_id},
        }

        from app.pc.workers.processing import process_message
        result = await process_message({}, payload)
        agent_response = result.get("response", "")

        # Send text response
        await ws.send_json({
            "type": "response",
            "text": agent_response,
            "audio_follows": True,
        })

        # Generate and send TTS audio
        tts_result = await synthesize_speech(agent_response, save_to_file=False)
        audio_bytes = tts_result.get("audio_bytes")
        if audio_bytes:
            # Send in chunks for streaming
            CHUNK_SIZE = 4096
            for i in range(0, len(audio_bytes), CHUNK_SIZE):
                await ws.send_bytes(audio_bytes[i:i + CHUNK_SIZE])

            await ws.send_json({"type": "audio_end"})

    except Exception as e:
        await ws.send_json({"type": "error", "message": f"Agent processing failed: {str(e)}"})
