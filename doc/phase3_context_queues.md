# Fase 3: Gestión de Contexto y Colas

**Estado**: Completado ✅
**Fecha**: Enero 2026

## Objetivos Alcanzados

Se estableció el "cerebro" y el "sistema nervioso" de la plataforma. La capa de Colas (Layer 4) ahora gestiona el procesamiento asíncrono robusto, mientras que el Context Engineer (Layer 2) asegura que el LLM reciba información optimizada, inteligente y costo-eficiente.

## Arquitectura Implementada

### 1. Sistema de Colas (Layer 4)

Se reemplazó la dependencia inicial de BullMQ (Node.js) por **ARQ** (Async Redis Queue), una solución nativa de Python/Asyncio que se integra perfectamente con FastAPI.

- **Colas Prioritarias**:
  - `critical_queue`: Para tareas en tiempo real (respuestas de voz/chat).
  - `standard_queue`: Para procesamiento general de mensajes.
  - `background_queue`: Para tareas de mantenimiento (resúmenes, analítica).
- **Infraestructura**:
  - `WorkerSettings`: Configuración centralizada de concurrencia y timeouts.
  - `Redis Connection`: Pool optimizado para gestión de trabajos.

### 2. Context Engineer (Layer 2)

El motor encargado de gestionar la "Memoria" del agente.

- **Token Counter de Alta Precisión**:
  - Implementación con `tiktoken` (biblioteca de OpenAI) para contar tokens exactos, evitando errores de límite y optimizando costos.
- **Estrategias de Compresión (Strategy Pattern)**:
  - `FullContextStrategy`: Para conversaciones cortas (< 4k tokens).
  - `SlidingWindowStrategy`: Para conversaciones largas (> 16k tokens), manteniendo siempre el System Prompt + los mensajes más recientes.
- **Memory Loader (Stub)**:
  - Servicio preparado para cargar contexto desde "Hot Memory" (Redis) y "Cold Memory" (Postgres).

### 3. Summarizer Worker & Fallback (Resiliencia)

Se creó un worker dedicado a resumir conversaciones antiguas para mantener el contexto limpio. Este componente introduce una regla arquitectónica crítica:

- **Estrategia de Fallback Automático**:
  1. **Intento 1 (Principal)**: Utiliza **GPT-4o-mini** (OpenAI) para generar el resumen.
  2. **Intento 2 (Respaldo)**: Si OpenAI falla (caída, timeout, rate limit), el sistema cambia automáticamente a **Gemini 1.5 Flash** (Google).
  3. **Error**: Si ambos fallan, la tarea se reintenta exponencialmente.

> Esta regla de fallback ahora es un estándar para cualquier implementación futura de LLM en el sistema.

## Diagrama de la Solución Fase 3

<!-- Generation Failed for phase3_context_queues_diagrama_de_la_soluci_n_fase_3_1 -->
```mermaid
graph TD
    subgraph CONTEXT_LAYER["🧠 CONTEXT ENGINEER (Layer 2)"]
        A[Input Messages] --> B{Token Counter<br/>(tiktoken)}

        B -->|< 4000 Tokens| C[FullContextStrategy]
        B -->|> 16000 Tokens| D[SlidingWindowStrategy]

        C --> E[Contexto Optimizado]
        D --> E
    end

    subgraph QUEUE_LAYER["⚡ QUEUE SYSTEM (Layer 4)"]
        F[Redis Broker]

        subgraph QUEUES["Prioritized Queues"]
            Q1[Critical Queue<br/>(Realtime)]
            Q2[Standard Queue<br/>(General)]
            Q3[Background Queue<br/>(Maintenance)]
        end

        F --> Q1
        F --> Q2
        F --> Q3
    end

    subgraph WORKER_LAYER["⚙️ WORKERS"]
        W1[Summarizer Worker<br/>(Consumes Background)]

        Q3 --> W1

        subgraph FALLBACK_LOGIC["🛡️ FALLBACK STRATEGY"]
            W1 -->|1. Try| LLM1[Primary: OpenAI<br/>GPT-4o-mini]
            LLM1 -.->|Error/Timeout| LLM2[Fallback: Gemini<br/>1.5 Flash]

            LLM1 -->|Success| SAVE[Update DB]
            LLM2 -->|Success| SAVE
        end
    end

    E -.->|Feeding| F
```

## Guía de Configuración

Nuevas variables han sido agregadas al `.env` para controlar estos componentes:

```bash
# Colas
REDIS_QUEUE_URL=redis://localhost:6379/1

# Context Limits (Tokens)
CONTEXT_LIMIT_FULL=4000
CONTEXT_LIMIT_MAX=128000

# Modelos & Fallback
SUMMARIZER_MODEL_ID=gpt-4o-mini
FALLBACK_MODEL_ID=gemini-1.5-flash
GEMINI_API_KEY=AIzaSy...
```

## Siguientes Pasos

Con la memoria y las colas listas, la **Fase 4** se centrará en el Core Engine y la Orquestación: conectar LangGraph para que consuma este contexto y ejecute acciones de negocio reales.
