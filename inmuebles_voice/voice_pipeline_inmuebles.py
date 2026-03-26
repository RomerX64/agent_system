#!/usr/bin/env python3
"""
voice_pipeline_inmuebles.py
─────────────────────────────────────────────────────────────────────────────
Pipeline de voz ultra-baja latencia (<800ms) — Especializado en Inmuebles

MÓDULOS:
  1. Deepgram STT Streaming
  2. Acumulador Semántico
  3. Agente Micro-Decisor  (WAIT | RESPOND | ACT | SEARCH | REGISTER)
  4. Procesador Especulativo
  5. OpenAI Realtime API   (LLM + TTS)
  6. Reproductor de Audio
  ── NUEVOS ──────────────────────────────────────────────────────────────
  7. Grafo de Búsqueda de Inmuebles (RAG-ready, extracción paralela)
  8. Registrador de Inmuebles       (draft progresivo)
  9. Orquestador de Inmuebles       (router principal)

SALIDAS PROGRESIVAS (sin DB):
  on_search_params(SearchParams)  → parámetros de búsqueda actualizados en cada corte
  on_draft_update(PropertyDraft)  → draft de publicación actualizado en cada corte

Variables de entorno:
  DEEPGRAM_API_KEY
  OPENAI_API_KEY

Instalación:
  pip install deepgram-sdk openai pyaudio websockets
"""

import asyncio
import base64
import json
import os
import sys
import time
from copy import deepcopy
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Callable, Optional

import pyaudio
import websockets
from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions
from openai import AsyncOpenAI

# ══════════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════════════════

DEEPGRAM_API_KEY = os.environ.get("DEEPGRAM_API_KEY", "")
OPENAI_API_KEY   = os.environ.get("OPENAI_API_KEY", "")

MIC_SAMPLE_RATE  = 16_000
MIC_CHANNELS     = 1
MIC_CHUNK        = 1024

OUT_SAMPLE_RATE  = 24_000
OUT_CHUNK        = 512

SILENCE_TIMEOUT_S   = 0.9
MIN_WORDS_SPECULATE = 3
SPECULATIVE_WAIT_MS = 60

STT_MODEL          = "nova-2"
STT_LANGUAGE       = "es"
AGENT_MODEL        = "gpt-4o-mini"
GRAPH_MODEL        = "gpt-4o-mini"   # modelo para nodos del grafo
REALTIME_MODEL     = "gpt-4o-realtime-preview-2024-12-17"
REALTIME_VOICE     = "alloy"

SYSTEM_PROMPT = (
    "Eres un asistente especializado en bienes raíces. "
    "Ayudas a buscar y publicar inmuebles: casas, apartamentos, locales, fincas, terrenos. "
    "Responde de forma natural, concisa y directa, como en una conversación. "
    "Cuando el usuario busca un inmueble, confirma los parámetros que entendiste. "
    "Cuando el usuario quiere publicar, guíalo para completar la información."
)


# ══════════════════════════════════════════════════════════════════════════════
# ESTRUCTURAS DE DATOS — INMUEBLES
# ══════════════════════════════════════════════════════════════════════════════

# ── Tipos de operación e inmueble ─────────────────────────────────────────────

TIPOS_INMUEBLE = [
    "casa", "apartamento", "apto", "local", "oficina",
    "bodega", "finca", "lote", "terreno", "penthouse",
    "estudio", "habitacion", "parqueadero",
]

OPERACIONES = ["venta", "arriendo", "alquiler", "permuta"]

MONEDAS = ["COP", "USD", "EUR"]  # expandible

# ── SearchParams ──────────────────────────────────────────────────────────────

@dataclass
class SearchParams:
    """
    Parámetros de búsqueda de inmueble extraídos progresivamente del habla.
    Campos None = todavía no detectados. Se actualiza con cada corte semántico.
    """
    # Intención
    operacion:        Optional[str]   = None  # venta | arriendo
    tipo_inmueble:    Optional[str]   = None  # casa | apto | ...

    # Ubicación
    pais:             Optional[str]   = None
    ciudad:           Optional[str]   = None
    zona:             Optional[str]   = None
    barrio:           Optional[str]   = None

    # Precio
    precio_min:       Optional[float] = None
    precio_max:       Optional[float] = None
    moneda:           Optional[str]   = None

    # Área (m²)
    area_min:         Optional[float] = None
    area_max:         Optional[float] = None

    # Habitaciones / baños
    habitaciones_min: Optional[int]   = None
    banos_min:        Optional[int]   = None
    garajes_min:      Optional[int]   = None

    # Características booleanas
    piscina:          Optional[bool]  = None
    terraza:          Optional[bool]  = None
    jardin:           Optional[bool]  = None
    ascensor:         Optional[bool]  = None
    vigilancia:       Optional[bool]  = None
    amoblado:         Optional[bool]  = None
    mascotas:         Optional[bool]  = None
    estrato:          Optional[int]   = None  # Colombia
    antiguedad_max:   Optional[int]   = None  # años

    # Meta
    confianza:        float           = 0.0   # 0–1
    completo:         bool            = False  # suficiente para buscar?
    campos_faltantes: list            = field(default_factory=list)
    revision:         int             = 0     # cuántas veces se actualizó

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None and k not in
                ("confianza", "completo", "campos_faltantes", "revision")}

    def merge(self, other: "SearchParams") -> "SearchParams":
        """Fusiona: los campos no-None de `other` sobreescriben los de self."""
        merged = deepcopy(self)
        for f in other.__dataclass_fields__:
            val = getattr(other, f)
            if val is not None and f not in ("confianza", "completo", "campos_faltantes", "revision"):
                setattr(merged, f, val)
        merged.revision += 1
        return merged

    def compute_completeness(self) -> "SearchParams":
        """Calcula confianza y campos faltantes. Mínimo: operacion + tipo + ciudad."""
        required = ["operacion", "tipo_inmueble", "ciudad"]
        important = ["precio_max", "habitaciones_min", "area_min"]
        missing = [f for f in required if getattr(self, f) is None]
        missing += [f for f in important if getattr(self, f) is None]
        filled_required = all(getattr(self, f) is not None for f in required)
        total_fields = len(self.__dataclass_fields__) - 5  # excluir meta
        filled = sum(1 for f in self.__dataclass_fields__
                     if f not in ("confianza", "completo", "campos_faltantes", "revision")
                     and getattr(self, f) is not None)
        self.confianza      = min(1.0, filled / max(total_fields, 1))
        self.completo       = filled_required
        self.campos_faltantes = missing
        return self


# ── PropertyDraft ─────────────────────────────────────────────────────────────

@dataclass
class PropertyDraft:
    """
    Draft progresivo de publicación de inmueble.
    Se llena campo a campo a medida que el usuario habla.
    """
    # Básicos
    titulo:           Optional[str]   = None
    tipo_inmueble:    Optional[str]   = None
    operacion:        Optional[str]   = None

    # Ubicación
    pais:             Optional[str]   = None
    ciudad:           Optional[str]   = None
    zona:             Optional[str]   = None
    barrio:           Optional[str]   = None
    direccion:        Optional[str]   = None

    # Precio
    precio:           Optional[float] = None
    precio_negociable:Optional[bool]  = None
    moneda:           Optional[str]   = None
    admin_incluida:   Optional[bool]  = None
    valor_admin:      Optional[float] = None

    # Tamaños
    area_total:       Optional[float] = None  # m²
    area_construida:  Optional[float] = None
    area_privada:     Optional[float] = None

    # Habitaciones
    habitaciones:     Optional[int]   = None
    banos:            Optional[int]   = None
    medios_banos:     Optional[int]   = None
    garajes:          Optional[int]   = None
    deposito:         Optional[bool]  = None

    # Características
    piso:             Optional[int]   = None  # piso del apto
    num_pisos:        Optional[int]   = None  # pisos de la casa
    estrato:          Optional[int]   = None
    antiguedad:       Optional[int]   = None  # años
    estado:           Optional[str]   = None  # nuevo | usado | sobre planos

    # Amenidades
    piscina:          Optional[bool]  = None
    terraza:          Optional[bool]  = None
    balcon:           Optional[bool]  = None
    jardin:           Optional[bool]  = None
    bbq:              Optional[bool]  = None
    ascensor:         Optional[bool]  = None
    vigilancia:       Optional[bool]  = None
    conjunto:         Optional[bool]  = None
    gimnasio:         Optional[bool]  = None
    salon_comunal:    Optional[bool]  = None
    amoblado:         Optional[bool]  = None
    mascotas:         Optional[bool]  = None

    # Servicios
    gas:              Optional[bool]  = None
    internet:         Optional[bool]  = None
    calefaccion:      Optional[bool]  = None
    aire_acondicionado: Optional[bool]= None

    # Descripción
    descripcion:      Optional[str]   = None
    caracteristicas_adicionales: list = field(default_factory=list)

    # Meta (no se envía al sistema de búsqueda)
    completitud:      float           = 0.0
    campos_faltantes: list            = field(default_factory=list)
    campos_llenos:    list            = field(default_factory=list)
    revision:         int             = 0
    listo_publicar:   bool            = False

    # Campos obligatorios para publicar
    _OBLIGATORIOS = [
        "tipo_inmueble", "operacion", "ciudad",
        "precio", "area_total", "habitaciones",
    ]
    # Campos importantes (no obligatorios pero deseables)
    _IMPORTANTES = [
        "descripcion", "banos", "garajes", "estrato",
        "estado", "zona", "barrio",
    ]

    def merge(self, other: "PropertyDraft") -> "PropertyDraft":
        merged = deepcopy(self)
        for f in other.__dataclass_fields__:
            if f.startswith("_") or f in (
                "completitud", "campos_faltantes", "campos_llenos",
                "revision", "listo_publicar"
            ):
                continue
            val = getattr(other, f)
            if val is not None:
                if isinstance(val, list) and val:
                    existing = getattr(merged, f) or []
                    setattr(merged, f, list(set(existing + val)))
                elif val is not None:
                    setattr(merged, f, val)
        merged.revision += 1
        return merged

    def compute_completeness(self) -> "PropertyDraft":
        all_fields = [
            f for f in self.__dataclass_fields__
            if not f.startswith("_") and f not in (
                "completitud", "campos_faltantes", "campos_llenos",
                "revision", "listo_publicar", "caracteristicas_adicionales"
            )
        ]
        llenos   = [f for f in all_fields if getattr(self, f) is not None]
        faltantes_ob = [f for f in self._OBLIGATORIOS if getattr(self, f) is None]
        faltantes_im = [f for f in self._IMPORTANTES  if getattr(self, f) is None]

        self.campos_llenos    = llenos
        self.campos_faltantes = faltantes_ob + faltantes_im
        self.completitud      = len(llenos) / max(len(all_fields), 1)
        self.listo_publicar   = len(faltantes_ob) == 0
        return self

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items()
                if not k.startswith("_") and v is not None
                and k not in ("completitud", "campos_faltantes", "campos_llenos",
                              "revision", "listo_publicar")}

    def preview(self) -> str:
        """Resumen legible del estado actual del draft."""
        d = self.to_dict()
        lines = [f"  {k}: {v}" for k, v in d.items() if k not in
                 ("descripcion", "caracteristicas_adicionales")]
        pct = int(self.completitud * 100)
        status = "✅ Listo" if self.listo_publicar else f"⏳ {pct}%"
        missing = ", ".join(self.campos_faltantes[:4]) or "—"
        return (
            f"[Draft {status}]\n"
            + "\n".join(lines)
            + f"\n  faltan: {missing}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# ESTRUCTURAS DE DATOS — PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

class Decision(Enum):
    WAIT     = "WAIT"
    RESPOND  = "RESPOND"
    ACT      = "ACT"
    SEARCH   = "SEARCH"    # Nuevo: usuario busca inmueble
    REGISTER = "REGISTER"  # Nuevo: usuario quiere publicar


@dataclass
class SemanticCut:
    text:      str
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentResult:
    decision: Decision
    intent:   str
    cuts:     list


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 1 — DEEPGRAM STT STREAMING
# ══════════════════════════════════════════════════════════════════════════════

class DeepgramSTTStream:
    def __init__(self, on_partial: Callable, on_cut: Callable):
        self._on_partial = on_partial
        self._on_cut     = on_cut
        self._client     = DeepgramClient(DEEPGRAM_API_KEY)
        self._conn       = None
        self._running    = False

    async def start(self):
        self._running = True
        self._conn    = self._client.listen.asyncwebsocket.v("1")
        self._conn.on(LiveTranscriptionEvents.Transcript, self._handle_transcript)
        self._conn.on(LiveTranscriptionEvents.Error,      self._handle_error)

        opts = LiveOptions(
            model            = STT_MODEL,
            language         = STT_LANGUAGE,
            smart_format     = True,
            punctuate        = True,
            interim_results  = True,
            utterance_end_ms = "1200",
            vad_events       = True,
            encoding         = "linear16",
            sample_rate      = MIC_SAMPLE_RATE,
            channels         = MIC_CHANNELS,
        )
        await self._conn.start(opts)
        asyncio.create_task(self._mic_loop())
        print("[STT] Deepgram conectado — escuchando...")

    async def _mic_loop(self):
        pa     = pyaudio.PyAudio()
        stream = pa.open(
            format            = pyaudio.paInt16,
            channels          = MIC_CHANNELS,
            rate              = MIC_SAMPLE_RATE,
            input             = True,
            frames_per_buffer = MIC_CHUNK,
        )
        try:
            while self._running:
                data = await asyncio.get_event_loop().run_in_executor(
                    None, stream.read, MIC_CHUNK, False
                )
                await self._conn.send(data)
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()

    async def _handle_transcript(self, *args, **kwargs):
        result = kwargs.get("result") or (args[1] if len(args) > 1 else None)
        if not result:
            return
        alt  = result.channel.alternatives[0]
        text = alt.transcript.strip()
        if not text:
            return
        if result.is_final:
            await self._on_cut(SemanticCut(text=text))
        else:
            await self._on_partial(text)

    async def _handle_error(self, *args, **kwargs):
        print(f"[STT] Error: {kwargs}")

    async def stop(self):
        self._running = False
        if self._conn:
            await self._conn.finish()


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 2 — ACUMULADOR SEMÁNTICO
# ══════════════════════════════════════════════════════════════════════════════

class SemanticAccumulator:
    def __init__(self):
        self.cuts:          list  = []
        self.partial:       str   = ""
        self._last_cut_ts:  float = time.time()

    def add_partial(self, text: str):
        self.partial = text

    def add_cut(self, cut: SemanticCut):
        self.cuts.append(cut)
        self.partial      = ""
        self._last_cut_ts = time.time()

    def reset(self):
        self.cuts.clear()
        self.partial      = ""
        self._last_cut_ts = time.time()

    def full_text(self) -> str:
        base = " ".join(c.text for c in self.cuts)
        return f"{base} {self.partial}".strip() if self.partial else base

    def confirmed_text(self) -> str:
        return " ".join(c.text for c in self.cuts)

    def fragments_for_agent(self) -> str:
        return "\n".join(f"[{i+1}] {c.text}" for i, c in enumerate(self.cuts))

    def silence_since_last_cut(self) -> float:
        return time.time() - self._last_cut_ts

    def has_content(self) -> bool:
        return bool(self.cuts)


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 3 — AGENTE MICRO-DECISOR (especializado en inmuebles)
# ══════════════════════════════════════════════════════════════════════════════

_AGENT_PROMPT = """\
Eres el agente decisor de un asistente de bienes raíces en tiempo real.
Recibes fragmentos semánticos (cortes de voz) del usuario, en orden.

Fragmentos:
{fragments}

Decide con JSON (sin explicaciones):
{{"decision": "<DECISION>", "intent": "<intención ≤5 palabras>"}}

Decisiones posibles:
- WAIT     → mensaje incompleto o ambiguo, necesitamos más contexto
- SEARCH   → el usuario está buscando un inmueble para comprar/arrendar
- REGISTER → el usuario quiere publicar/registrar un inmueble propio
- RESPOND  → pregunta general sobre inmuebles, precios, zonas, etc.
- ACT      → acción concreta: "muestra mis favoritos", "cancela", etc.

Reglas:
- Si hay cualquier mención de buscar/encontrar/quiero/necesito + inmueble → SEARCH
- Si hay mención de vender/arrendar/publicar/tengo un + inmueble → REGISTER
- Sé agresivo: si la intención es clara aunque falte gramática, decide ya.
- WAIT solo si realmente hay ambigüedad total.
"""


class MicroDecisionAgent:
    def __init__(self):
        self._client = AsyncOpenAI(api_key=OPENAI_API_KEY)

    async def decide(self, accumulator: SemanticAccumulator) -> AgentResult:
        if not accumulator.has_content():
            return AgentResult(Decision.WAIT, "", [])

        prompt = _AGENT_PROMPT.format(fragments=accumulator.fragments_for_agent())
        t0 = time.perf_counter()
        try:
            resp = await self._client.chat.completions.create(
                model           = AGENT_MODEL,
                messages        = [{"role": "user", "content": prompt}],
                max_tokens      = 60,
                temperature     = 0,
                response_format = {"type": "json_object"},
            )
            data     = json.loads(resp.choices[0].message.content or "{}")
            decision = Decision(data.get("decision", "WAIT"))
            intent   = data.get("intent", "")
        except Exception as exc:
            print(f"[Agent] Error: {exc}")
            decision, intent = Decision.WAIT, ""

        ms = (time.perf_counter() - t0) * 1000
        print(f"[Agent] {decision.value:8s} | '{intent}' | {ms:.0f}ms")
        return AgentResult(decision, intent, list(accumulator.cuts))


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 4 — PROCESADOR ESPECULATIVO
# ══════════════════════════════════════════════════════════════════════════════

class SpeculativeProcessor:
    def __init__(self):
        self._client    = AsyncOpenAI(api_key=OPENAI_API_KEY)
        self._task:     Optional[asyncio.Task] = None
        self._text:     str                    = ""
        self._lock      = asyncio.Lock()
        self._discarded = False

    def start(self, context: str):
        self._discard_current()
        self._text      = ""
        self._discarded = False
        self._task      = asyncio.create_task(self._generate(context))

    async def _generate(self, context: str):
        try:
            stream = await self._client.chat.completions.create(
                model    = AGENT_MODEL,
                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": context},
                ],
                max_tokens = 250,
                stream     = True,
            )
            async for chunk in stream:
                if self._discarded:
                    break
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    async with self._lock:
                        self._text += delta
        except (asyncio.CancelledError, Exception):
            pass

    async def get_draft(self, wait_ms: int = SPECULATIVE_WAIT_MS) -> str:
        await asyncio.sleep(wait_ms / 1000)
        async with self._lock:
            return self._text

    def discard(self):
        self._discard_current()

    def _discard_current(self):
        self._discarded = True
        if self._task and not self._task.done():
            self._task.cancel()


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 5 — OPENAI REALTIME API
# ══════════════════════════════════════════════════════════════════════════════

class OpenAIRealtimeVoice:
    _WS_URL = f"wss://api.openai.com/v1/realtime?model={REALTIME_MODEL}"

    def __init__(self, on_audio_chunk, on_text_chunk, on_response_done):
        self._on_audio  = on_audio_chunk
        self._on_text   = on_text_chunk
        self._on_done   = on_response_done
        self._ws        = None
        self._connected = False

    async def connect(self):
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "OpenAI-Beta":   "realtime=v1",
        }
        self._ws = await websockets.connect(
            self._WS_URL,
            extra_headers = headers,
            max_size      = 10 * 1024 * 1024,
            ping_interval = 20,
            ping_timeout  = 20,
        )
        self._connected = True
        await self._send({
            "type": "session.update",
            "session": {
                "modalities":          ["audio", "text"],
                "instructions":        SYSTEM_PROMPT,
                "voice":               REALTIME_VOICE,
                "input_audio_format":  "pcm16",
                "output_audio_format": "pcm16",
                "turn_detection":      None,
            },
        })
        asyncio.create_task(self._recv_loop())
        print("[Realtime] Conectado a OpenAI Realtime API ✓")

    async def respond_to(self, user_text: str):
        if not self._connected:
            await self.connect()
        await self._send({
            "type": "conversation.item.create",
            "item": {
                "type":    "message",
                "role":    "user",
                "content": [{"type": "input_text", "text": user_text}],
            },
        })
        await self._send({"type": "response.create"})

    async def _recv_loop(self):
        try:
            async for raw in self._ws:
                event = json.loads(raw)
                etype = event.get("type", "")
                if etype == "response.audio.delta":
                    await self._on_audio(base64.b64decode(event["delta"]))
                elif etype == "response.text.delta":
                    await self._on_text(event.get("delta", ""))
                elif etype == "response.done":
                    await self._on_done()
                elif etype == "error":
                    print(f"[Realtime] Error: {event.get('error', event)}")
        except websockets.exceptions.ConnectionClosed as exc:
            print(f"[Realtime] Conexión cerrada: {exc}")
            self._connected = False

    async def _send(self, payload: dict):
        if self._ws and self._connected:
            await self._ws.send(json.dumps(payload))

    async def disconnect(self):
        if self._ws:
            await self._ws.close()
        self._connected = False


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 6 — REPRODUCTOR DE AUDIO
# ══════════════════════════════════════════════════════════════════════════════

class AudioPlayer:
    def __init__(self):
        self._pa     = pyaudio.PyAudio()
        self._stream = self._pa.open(
            format            = pyaudio.paInt16,
            channels          = 1,
            rate              = OUT_SAMPLE_RATE,
            output            = True,
            frames_per_buffer = OUT_CHUNK,
        )

    async def play(self, pcm: bytes):
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._stream.write, pcm)

    def close(self):
        self._stream.stop_stream()
        self._stream.close()
        self._pa.terminate()


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 7 — GRAFO DE BÚSQUEDA DE INMUEBLES
# ══════════════════════════════════════════════════════════════════════════════
#
# Arquitectura:
#
#   Texto acumulado
#       │
#       ├──► Nodo A: Operación + Tipo      ──┐
#       ├──► Nodo B: Ubicación             ──┤
#       ├──► Nodo C: Precio + Moneda       ──┼──► Agregador ──► SearchParams
#       ├──► Nodo D: Área + Habitaciones   ──┤
#       └──► Nodo E: Características       ──┘
#
# Todos los nodos corren en PARALELO (asyncio.gather) para minimizar latencia.
# Latencia total ≈ latencia del nodo más lento (~300–500ms para gpt-4o-mini).
# ─────────────────────────────────────────────────────────────────────────────

# Prompts de nodos — cada uno extrae solo su dimensión
_NODE_SISTEMA = (
    "Extrae información de bienes raíces del texto. "
    "Responde SOLO con JSON válido. "
    "Si no hay información para un campo, omítelo (no pongas null). "
    "No inventes datos que no estén en el texto."
)

_NODE_A_PROMPT = """\
Del siguiente texto, extrae solo:
- operacion: "venta" | "arriendo" | "alquiler" | "permuta"
- tipo_inmueble: "casa" | "apartamento" | "local" | "oficina" | "bodega" |
                 "finca" | "lote" | "terreno" | "penthouse" | "estudio" |
                 "habitacion" | "parqueadero"

Texto: {text}
JSON:"""

_NODE_B_PROMPT = """\
Del siguiente texto, extrae solo la ubicación:
- pais, ciudad, zona, barrio

Texto: {text}
JSON:"""

_NODE_C_PROMPT = """\
Del siguiente texto, extrae solo precios:
- precio_min (número), precio_max (número)
- moneda: "COP" | "USD" | "EUR"
  (si dice "pesos" → COP, "dólares"/"dolares" → USD)
- Si dice "hasta X" → precio_max=X
- Si dice "desde X" → precio_min=X
- Si dice "X millones" → multiplica por 1_000_000

Texto: {text}
JSON:"""

_NODE_D_PROMPT = """\
Del siguiente texto, extrae solo métricas físicas:
- area_min (m²), area_max (m²)
- habitaciones_min (int)
- banos_min (int)
- garajes_min (int)

Texto: {text}
JSON:"""

_NODE_E_PROMPT = """\
Del siguiente texto, extrae características booleanas (true si se menciona):
- piscina, terraza, jardin, ascensor, vigilancia, amoblado, mascotas
- estrato (1–6, Colombia)
- antiguedad_max (años máximos)

Texto: {text}
JSON:"""


class SearchGraphNode:
    """Un nodo del grafo: llama al LLM con su prompt especializado."""

    def __init__(self, name: str, prompt_template: str):
        self.name     = name
        self._prompt  = prompt_template
        self._client  = AsyncOpenAI(api_key=OPENAI_API_KEY)

    async def run(self, text: str) -> dict:
        t0 = time.perf_counter()
        try:
            resp = await self._client.chat.completions.create(
                model    = GRAPH_MODEL,
                messages = [
                    {"role": "system", "content": _NODE_SISTEMA},
                    {"role": "user",   "content": self._prompt.format(text=text)},
                ],
                max_tokens      = 120,
                temperature     = 0,
                response_format = {"type": "json_object"},
            )
            raw  = resp.choices[0].message.content or "{}"
            data = json.loads(raw)
        except Exception as exc:
            print(f"[Nodo {self.name}] Error: {exc}")
            data = {}
        ms = (time.perf_counter() - t0) * 1000
        print(f"[Nodo {self.name}] {data} | {ms:.0f}ms")
        return data


class RealEstateSearchGraph:
    """
    Grafo de búsqueda de inmuebles.

    Uso:
        graph = RealEstateSearchGraph(on_params_update=mi_callback)
        await graph.process_cut(accumulator)   # llamar en cada corte semántico

    on_params_update(SearchParams) se llama de forma progresiva:
      - después de cada corte semántico
      - con el estado acumulado más reciente
    """

    def __init__(self, on_params_update: Callable):
        self._on_update   = on_params_update
        self._current     = SearchParams()
        self._nodes = [
            SearchGraphNode("A-Tipo",      _NODE_A_PROMPT),
            SearchGraphNode("B-Ubicación", _NODE_B_PROMPT),
            SearchGraphNode("C-Precio",    _NODE_C_PROMPT),
            SearchGraphNode("D-Área",      _NODE_D_PROMPT),
            SearchGraphNode("E-Features",  _NODE_E_PROMPT),
        ]

    async def process_cut(self, accumulator: SemanticAccumulator):
        """
        Ejecuta todos los nodos en paralelo sobre el texto acumulado.
        Fusiona resultados con el estado previo y emite la actualización.
        """
        text = accumulator.confirmed_text()
        if not text.strip():
            return

        # Todos los nodos en paralelo
        t0     = time.perf_counter()
        results = await asyncio.gather(*[n.run(text) for n in self._nodes])
        merged = {}
        for r in results:
            merged.update(r)

        # Construir SearchParams parcial con los nuevos datos
        new_params = self._dict_to_search_params(merged)

        # Fusionar con el estado acumulado
        self._current = self._current.merge(new_params)
        self._current.compute_completeness()

        ms = (time.perf_counter() - t0) * 1000
        _log_search_params(self._current, ms)

        # Emitir actualización progresiva
        await self._on_update(self._current)

    def reset(self):
        self._current = SearchParams()

    def get_current(self) -> SearchParams:
        return deepcopy(self._current)

    @staticmethod
    def _dict_to_search_params(d: dict) -> SearchParams:
        """Convierte dict raw del LLM a SearchParams, ignorando claves inválidas."""
        valid = {f for f in SearchParams.__dataclass_fields__
                 if f not in ("confianza", "completo", "campos_faltantes", "revision")}
        filtered = {k: v for k, v in d.items() if k in valid}

        # Normalización
        if "operacion" in filtered:
            op = filtered["operacion"].lower()
            filtered["operacion"] = "arriendo" if op in ("alquiler", "arrendamiento") else op
        if "tipo_inmueble" in filtered:
            ti = filtered["tipo_inmueble"].lower()
            filtered["tipo_inmueble"] = "apartamento" if ti in ("apto", "dpto", "departamento") else ti
        if "moneda" in filtered:
            filtered["moneda"] = filtered["moneda"].upper()

        return SearchParams(**filtered)


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 8 — REGISTRADOR DE INMUEBLES (Draft Progresivo)
# ══════════════════════════════════════════════════════════════════════════════
#
# Extrae campos del inmueble a publicar a medida que el usuario los menciona.
# No escribe en ninguna base de datos; solo construye y emite el draft.
# ─────────────────────────────────────────────────────────────────────────────

_REGISTER_SISTEMA = (
    "Extrae datos de un inmueble que el propietario quiere publicar. "
    "Responde SOLO con JSON válido. "
    "Omite campos sin información (no pongas null). "
    "No inventes datos."
)

_REGISTER_PROMPT = """\
El propietario está describiendo su inmueble en voz. Extrae todos los datos disponibles:

Campos posibles:
  titulo, tipo_inmueble, operacion,
  pais, ciudad, zona, barrio, direccion,
  precio (número), precio_negociable (bool), moneda, admin_incluida (bool), valor_admin (número),
  area_total (m²), area_construida (m²), area_privada (m²),
  habitaciones (int), banos (int), medios_banos (int), garajes (int), deposito (bool),
  piso (int), num_pisos (int), estrato (1–6), antiguedad (años), estado ("nuevo"|"usado"|"sobre planos"),
  piscina, terraza, balcon, jardin, bbq, ascensor, vigilancia, conjunto, gimnasio,
  salon_comunal, amoblado, mascotas,
  gas, internet, calefaccion, aire_acondicionado,
  descripcion (texto libre del propietario),
  caracteristicas_adicionales (lista de strings con features no contempladas arriba)

Conversión:
  - "X millones" → X * 1_000_000
  - "pesos" → moneda: "COP"
  - "dólares" → moneda: "USD"
  - "arrendamiento/alquiler" → operacion: "arriendo"
  - "apto/dpto" → tipo_inmueble: "apartamento"

Texto del propietario:
{text}

JSON:"""

_QUESTIONS_PROMPT = """\
El propietario quiere publicar un inmueble. Estos son los datos que ya tenemos:
{filled}

Estos campos obligatorios faltan: {missing}

Genera la SIGUIENTE pregunta más natural para obtener el campo más importante que falta.
Solo una pregunta, breve y conversacional. No saludes. Responde en español.
"""


class PropertyRegistrar:
    """
    Extrae progresivamente los datos del inmueble a publicar.

    Uso:
        registrar = PropertyRegistrar(on_draft_update=mi_callback)
        await registrar.process_cut(accumulator)

    on_draft_update(PropertyDraft) se llama con el draft actualizado en cada corte.

    get_next_question() → str: pregunta para completar campos faltantes.
    """

    def __init__(self, on_draft_update: Callable):
        self._on_update = on_draft_update
        self._current   = PropertyDraft()
        self._client    = AsyncOpenAI(api_key=OPENAI_API_KEY)

    async def process_cut(self, accumulator: SemanticAccumulator):
        text = accumulator.confirmed_text()
        if not text.strip():
            return

        t0 = time.perf_counter()
        try:
            resp = await self._client.chat.completions.create(
                model    = GRAPH_MODEL,
                messages = [
                    {"role": "system", "content": _REGISTER_SISTEMA},
                    {"role": "user",   "content": _REGISTER_PROMPT.format(text=text)},
                ],
                max_tokens      = 400,
                temperature     = 0,
                response_format = {"type": "json_object"},
            )
            raw  = resp.choices[0].message.content or "{}"
            data = json.loads(raw)
        except Exception as exc:
            print(f"[Registrar] Error extracción: {exc}")
            data = {}

        new_draft    = self._dict_to_draft(data)
        self._current = self._current.merge(new_draft)
        self._current.compute_completeness()

        ms = (time.perf_counter() - t0) * 1000
        _log_draft(self._current, ms)

        await self._on_update(self._current)

    async def get_next_question(self) -> str:
        """
        Genera la siguiente pregunta para completar el draft.
        Usar para guiar al propietario de forma conversacional.
        """
        self._current.compute_completeness()
        if self._current.listo_publicar:
            return "El inmueble está listo para publicar. ¿Deseas revisar algo más?"

        filled  = ", ".join(self._current.campos_llenos[:8]) or "ninguno"
        missing = ", ".join(self._current.campos_faltantes[:4])

        try:
            resp = await self._client.chat.completions.create(
                model    = AGENT_MODEL,
                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": _QUESTIONS_PROMPT.format(
                        filled=filled, missing=missing
                    )},
                ],
                max_tokens = 80,
                temperature = 0.3,
            )
            return resp.choices[0].message.content.strip()
        except Exception as exc:
            print(f"[Registrar] Error pregunta: {exc}")
            return f"¿Puedes decirme {self._current.campos_faltantes[0] if self._current.campos_faltantes else 'más detalles'}?"

    def reset(self):
        self._current = PropertyDraft()

    def get_current(self) -> PropertyDraft:
        return deepcopy(self._current)

    @staticmethod
    def _dict_to_draft(d: dict) -> PropertyDraft:
        valid  = set(PropertyDraft.__dataclass_fields__.keys())
        skip   = {"completitud", "campos_faltantes", "campos_llenos",
                  "revision", "listo_publicar"}
        clean  = {k: v for k, v in d.items() if k in valid and k not in skip}

        # Normalización
        if "moneda" in clean:
            clean["moneda"] = clean["moneda"].upper()
        if "operacion" in clean:
            op = clean["operacion"].lower()
            clean["operacion"] = "arriendo" if op in ("alquiler", "arrendamiento") else op
        if "tipo_inmueble" in clean:
            ti = clean["tipo_inmueble"].lower()
            clean["tipo_inmueble"] = "apartamento" if ti in ("apto", "dpto", "departamento") else ti

        return PropertyDraft(**clean)


# ══════════════════════════════════════════════════════════════════════════════
# MÓDULO 9 — ORQUESTADOR DE INMUEBLES
# ══════════════════════════════════════════════════════════════════════════════

class RealEstateOrchestrator:
    """
    Router principal. Según la decisión del agente, delega a:
      - SearchGraph    → SEARCH
      - PropertyRegistrar → REGISTER
      - Realtime API   → RESPOND/ACT

    También coordina el texto de respuesta del LLM con la acción de voz.
    """

    def __init__(
        self,
        realtime:           OpenAIRealtimeVoice,
        on_search_params:   Callable,   # on_search_params(SearchParams) → progressive
        on_draft_update:    Callable,   # on_draft_update(PropertyDraft) → progressive
    ):
        self._realtime    = realtime
        self._search_graph = RealEstateSearchGraph(on_params_update=on_search_params)
        self._registrar    = PropertyRegistrar(on_draft_update=on_draft_update)
        self._mode:    Optional[str] = None  # "search" | "register" | None

    async def handle(
        self,
        result:      AgentResult,
        accumulator: SemanticAccumulator,
        speculative: SpeculativeProcessor,
    ):
        decision = result.decision
        text     = accumulator.confirmed_text()

        # ── Búsqueda ──────────────────────────────────────────────────────────
        if decision == Decision.SEARCH:
            self._mode = "search"
            # Extracción de parámetros (paralelo, no bloquea la respuesta de voz)
            asyncio.create_task(self._search_graph.process_cut(accumulator))

            # Respuesta de voz: confirmar lo entendido
            params   = self._search_graph.get_current()
            voice_ctx = self._build_search_voice_ctx(text, params)
            await self._realtime.respond_to(voice_ctx)

        # ── Registro ──────────────────────────────────────────────────────────
        elif decision == Decision.REGISTER:
            self._mode = "register"
            # Extracción del draft (paralelo)
            asyncio.create_task(self._registrar.process_cut(accumulator))

            # Siguiente pregunta para completar el draft
            question = await self._registrar.get_next_question()
            voice_ctx = self._build_register_voice_ctx(text, question)
            await self._realtime.respond_to(voice_ctx)

        # ── Respuesta general ─────────────────────────────────────────────────
        elif decision in (Decision.RESPOND, Decision.ACT):
            # Si estamos en modo búsqueda/registro, continuamos extrayendo
            if self._mode == "search":
                asyncio.create_task(self._search_graph.process_cut(accumulator))
            elif self._mode == "register":
                asyncio.create_task(self._registrar.process_cut(accumulator))

            await self._realtime.respond_to(text)

    def reset_search(self):
        self._search_graph.reset()
        self._mode = None

    def reset_register(self):
        self._registrar.reset()
        self._mode = None

    def get_search_params(self) -> SearchParams:
        return self._search_graph.get_current()

    def get_draft(self) -> PropertyDraft:
        return self._registrar.get_current()

    # ── Builders de contexto para la voz ──────────────────────────────────────

    @staticmethod
    def _build_search_voice_ctx(user_text: str, params: SearchParams) -> str:
        """
        Arma un prompt que le dice al LLM qué parámetros ya detectamos,
        para que confirme en voz y pregunte lo que falta.
        """
        detected = json.dumps(params.to_dict(), ensure_ascii=False)
        missing  = ", ".join(params.campos_faltantes[:3]) if params.campos_faltantes else "ninguno"
        return (
            f"El usuario dijo: '{user_text}'\n\n"
            f"Parámetros de búsqueda detectados hasta ahora: {detected}\n"
            f"Campos que aún faltan: {missing}\n\n"
            f"Confirma brevemente lo que entendiste y pregunta por UN campo faltante "
            f"si lo hay. Sé natural y conciso."
        )

    @staticmethod
    def _build_register_voice_ctx(user_text: str, next_question: str) -> str:
        return (
            f"El propietario dijo: '{user_text}'\n\n"
            f"Siguiente pregunta para completar la publicación: '{next_question}'\n\n"
            f"Confirma brevemente lo que registraste y haz la pregunta al propietario."
        )


# ══════════════════════════════════════════════════════════════════════════════
# ORQUESTADOR PRINCIPAL (PIPELINE)
# ══════════════════════════════════════════════════════════════════════════════

class VoicePipeline:
    """
    Conecta todos los módulos. Ciclo de vida por turno:

    1. Deepgram emite partials → especulación inicia en background
    2. Deepgram emite is_final → SemanticCut → acumulador
    3. MicroAgent decide: WAIT | SEARCH | REGISTER | RESPOND | ACT
    4. RealEstateOrchestrator:
         SEARCH   → SearchGraph extrae params (paralelo) + Realtime responde
         REGISTER → PropertyRegistrar extrae draft (paralelo) + Realtime pregunta
         RESPOND  → Realtime responde directo
    5. on_search_params / on_draft_update → callbacks para tu UI/backend
    6. Reset del acumulador → listo para el próximo turno
    """

    def __init__(
        self,
        on_search_params: Optional[Callable] = None,
        on_draft_update:  Optional[Callable] = None,
    ):
        # Callbacks externos (conectar tu UI/backend aquí)
        self._on_search = on_search_params or _default_search_cb
        self._on_draft  = on_draft_update  or _default_draft_cb

        self._accumulator  = SemanticAccumulator()
        self._agent        = MicroDecisionAgent()
        self._speculative  = SpeculativeProcessor()
        self._player       = AudioPlayer()
        self._realtime     = OpenAIRealtimeVoice(
            on_audio_chunk   = self._player.play,
            on_text_chunk    = self._on_text_delta,
            on_response_done = self._on_response_done,
        )
        self._orchestrator = RealEstateOrchestrator(
            realtime         = self._realtime,
            on_search_params = self._on_search,
            on_draft_update  = self._on_draft,
        )
        self._stt = DeepgramSTTStream(
            on_partial = self._on_partial,
            on_cut     = self._on_semantic_cut,
        )

        self._responding    = False
        self._response_text = ""

    # ── Callbacks STT ─────────────────────────────────────────────────────────

    async def _on_partial(self, text: str):
        self._accumulator.add_partial(text)
        if self._responding:
            return
        full = self._accumulator.full_text()
        if len(full.split()) >= MIN_WORDS_SPECULATE:
            self._speculative.start(full)

    async def _on_semantic_cut(self, cut: SemanticCut):
        self._accumulator.add_cut(cut)
        print(f"\n[Corte #{len(self._accumulator.cuts)}] \"{cut.text}\"")
        if self._responding:
            return
        await self._evaluate()

    # ── Decisión y despacho ───────────────────────────────────────────────────

    async def _evaluate(self):
        result = await self._agent.decide(self._accumulator)
        if result.decision == Decision.WAIT:
            print("[Pipeline] WAIT — acumulando más contexto...")
            return

        self._responding    = True
        self._response_text = ""
        await self._orchestrator.handle(result, self._accumulator, self._speculative)

    # ── Callbacks Realtime ────────────────────────────────────────────────────

    async def _on_text_delta(self, delta: str):
        self._response_text += delta
        print(delta, end="", flush=True)

    async def _on_response_done(self):
        print(f"\n[Pipeline] ✓ Respuesta ({len(self._response_text)} chars)")
        self._accumulator.reset()
        self._speculative.discard()
        self._responding    = False
        self._response_text = ""

    # ── Watchdog silencio ─────────────────────────────────────────────────────

    async def _silence_watchdog(self):
        while True:
            await asyncio.sleep(0.15)
            if (
                not self._responding
                and self._accumulator.has_content()
                and self._accumulator.silence_since_last_cut() > SILENCE_TIMEOUT_S
            ):
                print("[Watchdog] Silencio → evaluando...")
                await self._evaluate()
                self._accumulator._last_cut_ts = time.time()

    # ── Arranque ──────────────────────────────────────────────────────────────

    async def run(self):
        _banner()
        if not DEEPGRAM_API_KEY or not OPENAI_API_KEY:
            print("ERROR: Define DEEPGRAM_API_KEY y OPENAI_API_KEY.")
            sys.exit(1)

        await self._realtime.connect()
        await self._stt.start()
        asyncio.create_task(self._silence_watchdog())

        try:
            await asyncio.Event().wait()
        except (KeyboardInterrupt, asyncio.CancelledError):
            pass
        finally:
            print("\n[Pipeline] Deteniendo...")
            await self._stt.stop()
            await self._realtime.disconnect()
            self._player.close()
            print("[Pipeline] ¡Hasta luego!")

    # ── Acceso a estados (para integrar con tu backend) ───────────────────────

    def get_search_params(self) -> SearchParams:
        return self._orchestrator.get_search_params()

    def get_draft(self) -> PropertyDraft:
        return self._orchestrator.get_draft()

    # Agregar funcion de detener para manejar detención desde app.py si es necesario
    async def stop(self):
        await self._stt.stop()
        await self._realtime.disconnect()
        self._player.close()


# ══════════════════════════════════════════════════════════════════════════════
# CALLBACKS POR DEFECTO (reemplazar con tu lógica de UI/backend)
# ══════════════════════════════════════════════════════════════════════════════

async def _default_search_cb(params: SearchParams):
    pct = int(params.confianza * 100)
    print(f"\n{'─'*60}")
    print(f"[SearchParams] rev={params.revision} | confianza={pct}% | completo={params.completo}")
    print(json.dumps(params.to_dict(), ensure_ascii=False, indent=2))
    print(f"Faltan: {params.campos_faltantes}")
    print(f"{'─'*60}\n")


async def _default_draft_cb(draft: PropertyDraft):
    print(f"\n{'─'*60}")
    print(draft.preview())
    print(f"{'─'*60}\n")


def _log_search_params(p: SearchParams, ms: float):
    filled = len([f for f in p.__dataclass_fields__
                  if f not in ("confianza", "completo", "campos_faltantes", "revision")
                  and getattr(p, f) is not None])
    print(f"[SearchGraph] {filled} campos | {int(p.confianza*100)}% | {ms:.0f}ms")


def _log_draft(d: PropertyDraft, ms: float):
    print(f"[Registrar] {int(d.completitud*100)}% completo | listo={d.listo_publicar} | {ms:.0f}ms")


def _banner():
    print("Voice Pipeline Inmuebles Inicializado")


if __name__ == "__main__":
    pass
