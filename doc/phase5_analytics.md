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

![Diagrama: phase5_analytics_diagrama_de_flujo_fase_5_1](./assets/phase5_analytics_diagrama_de_flujo_fase_5_1.png)
