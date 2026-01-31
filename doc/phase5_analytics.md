# Fase 5: Motor de Analítica (Analytics Engine)

## Resumen

El Motor de Analítica (Layer 5) es responsable de evaluar la calidad de las conversaciones, detectar errores y encontrar patrones de mejora continua. Funciona de manera asíncrona y escalonada en 3 niveles (L1, L2, L3) para equilibrar costo y profundidad.

## Arquitectura Implementada

### 1. Modelos de Datos (`core/engine/analytics/models.py`)

Utilizamos PostgreSQL con SQLAlchemy para almacenar métricas estructuradas.

- **`ConversationAnalyticsBasic` (L1)**: Almacena métricas rápidas por conversación.
  - `sentiment`: Sentimiento general (positivo/neutral/negativo).
  - `success_status`: Si se cumplió el objetivo.
  - `requires_deep_analysis`: Flag que dispara el nivel L2.
- **`ConversationAnalyticsDeep` (L2)**: Análisis cualitativo detallado.
  - `quality_score`: Puntuación 0-10.
  - `issues_detected`: JSON con errores específicos.
  - `recommendations`: Sugerencias de mejora.
- **`AnalyticsPatterns` (L3)**: Agregación de tendencias temporales.

### 2. Servicio de Analítica (`app/pc/services/analytics_service.py`)

Clase `AnalyticsService` que orquesta las llamadas a LLMs con estrategia de Fallback:

- **Primario**: OpenAI (`gpt-4o-mini` para L1, `gpt-4-turbo` para L2/L3).
- **Fallback**: Google Gemini (`gemini-1.5-flash` / `gemini-1.5-pro`).

### 3. Workers & Colas (`app/pc/workers/analytics.py`)

Implementación sobre **Arq** (Redis) para procesamiento en background.

- **`run_analytics_l1`**:
  - Trigger: Evento `CONVERSATION_ENDED` (simulado/hook).
  - Acción: Clasifica la conversación en < 2s.
  - Output: Guarda en DB y si detecta problemas, encola L2.
- **`run_analytics_l2`**:
  - Trigger: Flag `requires_deep_analysis` de L1.
  - Acción: Auditoría profunda costosa.
- **`run_analytics_l3`**:
  - Trigger: Cron Job (ej. diario/semanal).
  - Acción: Busca patrones en miles de conversaciones.

### 4. Prompts (`core/prompts/analytics.py`)

Plantillas optimizadas para devolver JSON estricto.

- `PROMPT_ANALYTICS_L1`: Clasificación rápida.
- `PROMPT_ANALYTICS_L2`: Auditoría de calidad.
- `PROMPT_ANALYTICS_L3`: Detección de tendencias.

## Flujo de Trabajo

1.  La conversación termina -> Se emite evento (o se llama directo al worker L1).
2.  **Worker L1** analiza con modelo ligero.
3.  Si L1 detecta fallo -> Encola trabajo para **Worker L2**.
4.  **Worker L2** realiza autopsia de la conversación con modelo potente.
5.  Periódicamente, **Worker L3** lee los registros de L2 y genera informes de patrones.

## Configuración

Variables de entorno requeridas:

```env
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=AIza...
REDIS_HOST=localhost
REDIS_PORT=6379
DATABASE_URL=postgresql+asyncpg://...
```

## Ejecución

Iniciar los workers de Arq:

## Diagrama de Flujo (Fase 5)

```mermaid
graph TD
    subgraph TRIGGERS["⚡ DISPARADORES"]
        T1[Event: conversation.ended]
        T2[L1 Decision: requires_deep_analysis]
        T3[Cron Job: Daily/Weekly]
    end

    subgraph WORKERS["⚙️ ARQ WORKERS (Redis)"]
        W1[Worker: run_analytics_l1]
        W2[Worker: run_analytics_l2]
        W3[Worker: run_analytics_l3]
    end

    subgraph SERVICE["🧠 ANALYTICS SERVICE"]
        S1{AnalyticsService}
        S2[L1: Rapid Classify<br/>gpt-4o-mini]
        S3[L2: Deep Audit<br/>gpt-4-turbo]
        S4[L3: Pattern Detect<br/>gpt-4-turbo]

        S1 --> S2
        S1 --> S3
        S1 --> S4

        FB[Fallback: Gemini 1.5]
        S2 -.->|Error| FB
        S3 -.->|Error| FB
        S4 -.->|Error| FB
    end

    subgraph DATABASE["💾 POSTGRESQL"]
        DB1[(ConversationAnalyticsBasic)]
        DB2[(ConversationAnalyticsDeep)]
        DB3[(AnalyticsPatterns)]
    end

    %% Flow L1
    T1 -->|Trigger| W1
    W1 -->|Call| S1
    S1 -->|Return| W1
    W1 -->|Save| DB1

    %% Flow L2
    W1 -->|If requires_deep_analysis| T2
    T2 -->|Trigger| W2
    W2 -->|Call| S1
    S1 -->|Return| W2
    W2 -->|Save| DB2

    %% Flow L3
    T3 -->|Trigger| W3
    W3 -->|Read| DB2
    W3 -->|Call| S1
    S1 -->|Return| W3
    W3 -->|Save| DB3

    style TRIGGERS fill:#fff4e1
    style WORKERS fill:#e1f5ff
    style SERVICE fill:#f0e1ff
    style DATABASE fill:#e1ffe1
```
