# Arquitectura del Sistema - Base Multi-Cliente

Este documento detalla la arquitectura profunda del sistema, diseñada para ser una plataforma base (Core) sobre la cual se construyen soluciones personalizadas para clientes.

La arquitectura se divide en 8 capas fundamentales.

## Capa 1: Canales y Recepción (Ingress)

Manejo unificado de texto, voz y streaming telefónico.

```mermaid
graph TD
    subgraph CANALES["🎯 CANALES DE ENTRADA"]
        A1[📱 WhatsApp Texto]
        A2[🎙️ WhatsApp Voz]
        A3[📞 Llamada Telefónica<br/>Twilio/Vonage]
    end

    subgraph RECEPCION["📥 CAPA DE RECEPCIÓN"]
        B1[FastAPI /webhook<br/>texto]
        B2[FastAPI /webhook<br/>audio]
        B3[FastAPI WebSocket<br/>/call/stream]
    end

    A1 -->|POST mensaje| B1
    A2 -->|POST audio_url| B2
    A3 -->|WebSocket| B3

    subgraph PROCESAMIENTO_ASYNC["⚙️ PROCESAMIENTO ASÍNCRONO"]
        C1[BullMQ Queue<br/>process_text]
        C2[BullMQ Queue<br/>process_voice]

        D1[Worker Texto]
        D2[Worker Voz]

        E1[OpenAI Whisper<br/>STT]
    end

    B1 --> C1
    B2 -->|1. Descarga audio| E1
    E1 -->|2. Transcripción| C2

    C1 --> D1
    C2 --> D2

    subgraph PROCESAMIENTO_REALTIME["⚡ PROCESAMIENTO TIEMPO REAL"]
        F1[Streaming Handler]
        F2[OpenAI Whisper<br/>Streaming STT]
    end

    B3 <-->|Audio chunks| F1
    F1 --> F2

    subgraph CORE_ENGINE["🧠 MOTOR INTELIGENTE COMPARTIDO"]
        G1[Context Manager<br/>Historial + Resúmenes]
        G2[LangGraph Agent<br/>Stateful Graph]
        G3[Qdrant RAG<br/>Vector Search]
        G4{OpenAI GPT-4}
        G5[Fallback Gemini]
    end

    D1 --> G1
    D2 --> G1
    F2 -->|Transcripción| G1

    G1 --> G2
    G2 --> G3
    G3 --> G2
    G2 --> G4
    G4 -->|Error| G5
    G4 -->|Success| H1[Respuesta Texto]
    G5 --> H1

    subgraph SALIDA_ASYNC["📤 SALIDA ASÍNCRONA"]
        I1[BullMQ Queue<br/>send_text]
        I2[BullMQ Queue<br/>send_voice]

        J1[Worker Send Texto]
        J2[Worker Send Voz]

        K1[OpenAI TTS<br/>Text-to-Speech]
    end

    H1 -->|Texto| I1
    H1 -->|Voz| K1
    K1 --> I2

    I1 --> J1
    I2 --> J2

    J1 --> A1
    J2 --> A2

    subgraph SALIDA_REALTIME["⚡ SALIDA STREAMING"]
        L1[OpenAI TTS<br/>Streaming]
        L2[SSE/WebSocket<br/>Stream Response]
    end

    H1 -->|Streaming| L1
    L1 --> L2
    L2 --> B3
    B3 --> A3

    subgraph PERSISTENCIA["💾 PERSISTENCIA"]
        M1[(PostgreSQL<br/>messages, calls, analytics)]
        M2[(Redis<br/>Cache + Sessions)]
    end

    G1 <--> M1
    G1 <--> M2

    style CANALES fill:#e1f5ff
    style PROCESAMIENTO_ASYNC fill:#fff4e1
    style PROCESAMIENTO_REALTIME fill:#ffe1e1
    style CORE_ENGINE fill:#f0e1ff
    style SALIDA_ASYNC fill:#e1ffe1
    style SALIDA_REALTIME fill:#ffe1f0
```

## Capa 2: Context Engineer

El motor de gestión de memoria y tokens.

```mermaid
graph TD
    subgraph INPUT["📥 ENTRADA"]
        A[Nuevo Mensaje del Usuario]
        B[conversation_id]
        C[user_id]
    end

    A --> D[Context Engineer]
    B --> D
    C --> D

    subgraph CONTEXT_ENGINE["🧠 CONTEXT ENGINEER - Motor Principal"]
        D --> E{Evaluación<br/>Inicial}

        E -->|1. Cargar Memoria| F[Memory Loader]

        F --> G[PostgreSQL:<br/>Historial Completo]
        F --> H[Redis:<br/>Sesión Activa]
        F --> I[Redis:<br/>Resúmenes Previos]

        G --> J[Conversación Raw<br/>Todos los mensajes]
        H --> K[Contexto Temporal<br/>Variables de sesión]
        I --> L[Resúmenes Generados<br/>Históricos]

        J --> M{Estrategia<br/>de Contexto}
        K --> M
        L --> M

        M -->|2. Calcular Tokens| N[Token Counter]

        N --> O[Cuenta tokens de:<br/>- Mensajes recientes<br/>- Resúmenes<br/>- System prompt<br/>- RAG docs potenciales]

        O --> P{Total Tokens<br/>Estimado}

        P -->|< 4000 tkn| Q1[Estrategia:<br/>CONTEXTO COMPLETO]
        P -->|4000-8000 tkn| Q2[Estrategia:<br/>RESUMEN PROGRESIVO]
        P -->|8000-16000 tkn| Q3[Estrategia:<br/>RESUMEN AGRESIVO]
        P -->|> 16000 tkn| Q4[Estrategia:<br/>SLIDING WINDOW]
    end

    subgraph STRATEGY_1["✅ ESTRATEGIA 1: Contexto Completo"]
        R1[No comprimir nada]
        R2[Enviar todos los mensajes]
        R3[Óptimo para:<br/>- Conversaciones nuevas<br/>- < 10 mensajes<br/>- Interacciones simples]
    end

    Q1 --> R1
    R1 --> R2

    subgraph STRATEGY_2["🔄 ESTRATEGIA 2: Resumen Progresivo"]
        S1[Dividir en Ventanas]
        S2[Ventana 1 antigua:<br/>Mensajes 1-20<br/>→ Generar RESUMEN]
        S3[Ventana 2 reciente:<br/>Mensajes 21-30<br/>→ Mantener COMPLETOS]
        S4[Contexto Final:<br/>Resumen + Recientes]
    end

    Q2 --> S1
    S1 --> S2
    S1 --> S3
    S2 --> S4
    S3 --> S4

    subgraph STRATEGY_3["⚡ ESTRATEGIA 3: Resumen Agresivo"]
        T1[Múltiples Resúmenes]
        T2[Ventana 1 muy antigua:<br/>Mensajes 1-30<br/>→ RESUMEN ALTO NIVEL]
        T3[Ventana 2 antigua:<br/>Mensajes 31-50<br/>→ RESUMEN DETALLADO]
        T4[Ventana 3 reciente:<br/>Mensajes 51-60<br/>→ COMPLETOS]
        T5[Contexto Final:<br/>Resumen multinivel]
    end

    Q3 --> T1
    T1 --> T2
    T1 --> T3
    T1 --> T4
    T2 --> T5
    T3 --> T5
    T4 --> T5

    subgraph STRATEGY_4["🪟 ESTRATEGIA 4: Sliding Window"]
        U1[Mantener solo N últimos]
        U2[Últimos 15 mensajes<br/>COMPLETOS]
        U3[Meta-resumen global<br/>de toda la conversación]
        U4[Contexto Final:<br/>Meta-resumen + Window]
        U5[⚠️ Conversación muy larga<br/>Considerar crear nueva sesión]
    end

    Q4 --> U1
    U1 --> U2
    U1 --> U3
    U2 --> U4
    U3 --> U4
    U4 --> U5

    subgraph SUMMARIZATION["📝 MOTOR DE RESÚMENES"]
        V1[Summarizer Engine]

        V2{Tipo de<br/>Resumen}

        V3[RESUMEN EXTRACTIVO<br/>Seleccionar mensajes clave]
        V4[RESUMEN ABSTRACTIVO<br/>LLM genera nuevo texto]
        V5[RESUMEN ESTRUCTURADO<br/>Extrae entidades + eventos]

        V6[LLM Especializado:<br/>GPT-4o-mini<br/>prompt optimizado]

        V7[Template de Resumen:<br/>- Intención principal<br/>- Datos recopilados<br/>- Estado actual<br/>- Pending questions]
    end

    S2 --> V1
    T2 --> V1
    T3 --> V1
    U3 --> V1

    V1 --> V2
    V2 --> V3
    V2 --> V4
    V2 --> V5

    V4 --> V6
    V6 --> V7

    subgraph MEMORY_TYPES["💾 TIPOS DE MEMORIA"]
        W1[WORKING MEMORY<br/>Redis - Sesión Activa<br/>TTL: 30 min]

        W2[SHORT-TERM MEMORY<br/>Últimos N mensajes<br/>PostgreSQL + Cache]

        W3[LONG-TERM MEMORY<br/>Resúmenes históricos<br/>PostgreSQL]

        W4[SEMANTIC MEMORY<br/>Hechos extraídos<br/>Qdrant vector store]
    end

    subgraph CONTEXT_ASSEMBLY["🔧 ENSAMBLAJE DE CONTEXTO"]
        X1[Context Assembler]

        X2[Combina todas las fuentes:<br/>1. System prompt base<br/>2. Resúmenes históricos<br/>3. Mensajes recientes<br/>4. Estado actual<br/>5. RAG documents<br/>6. Variables de sesión]

        X3[Priorización:<br/>Información más reciente<br/>y relevante primero]

        X4[Validación Final:<br/>¿Tokens < limit?]

        X5{Dentro del<br/>límite?}

        X6[✅ Contexto Listo]
        X7[❌ Comprimir más<br/>Eliminar info menos relevante]
    end

    R2 --> X1
    S4 --> X1
    T5 --> X1
    U4 --> X1

    V7 --> W3

    X1 --> X2
    X2 --> X3
    X3 --> X4
    X4 --> X5
    X5 -->|Sí| X6
    X5 -->|No| X7
    X7 --> X3

    subgraph OUTPUT["📤 SALIDA"]
        Y1[Contexto Optimizado<br/>Para LangGraph]

        Y2[Estructura:<br/>- messages: list<br/>- summary: str<br/>- state: dict<br/>- metadata: dict]

        Y3[Métricas:<br/>- total_tokens: int<br/>- compression_ratio: float<br/>- strategy_used: str]
    end

    X6 --> Y1
    Y1 --> Y2
    Y2 --> Y3

    subgraph TRIGGERS["⚡ TRIGGERS DE RESUMEN"]
        Z1[Trigger 1:<br/>Cada 5 mensajes]
        Z2[Trigger 2:<br/>Tokens > 3000]
        Z3[Trigger 3:<br/>Cambio de intención]
        Z4[Trigger 4:<br/>Sesión > 30 min]
        Z5[Trigger 5:<br/>Manual desde agente]
    end

    Z1 -.->|Activa| V1
    Z2 -.->|Activa| V1
    Z3 -.->|Activa| V1
    Z4 -.->|Activa| V1
    Z5 -.->|Activa| V1

    style CONTEXT_ENGINE fill:#f0e1ff
    style STRATEGY_1 fill:#e1ffe1
    style STRATEGY_2 fill:#fff4e1
    style STRATEGY_3 fill:#ffe1e1
    style STRATEGY_4 fill:#ffe1f0
    style SUMMARIZATION fill:#e1f5ff
```

## Capa 3: Abstracción Core/Custom

Separación crítica entre el motor inmutable y la lógica de cliente.

```mermaid
graph TD
    subgraph CORE_ENGINE["🔒 CORE ENGINE - Nunca se modifica"]
        A1[FastAPI Base<br/>Webhook handlers<br/>Health checks<br/>Metrics]

        A2[BullMQ Workers<br/>Message processor<br/>Voice processor<br/>Send handlers]

        A3[Context Engineer<br/>Burst detector<br/>Summarizer<br/>Memory manager]

        A4[Failure Manager<br/>Fallback logic<br/>Rate limiting<br/>Model rotation]

        A5[Analytics Engine<br/>L1, L2, L3<br/>Pattern detection<br/>Auto-improvement]

        A6[Event System<br/>Pub/Sub<br/>Event handlers<br/>Webhooks]
    end

    subgraph ABSTRACTION_LAYER["🔀 CAPA DE ABSTRACCIÓN"]
        B1[Agent Interface<br/>IConversationAgent]

        B2[Knowledge Interface<br/>IKnowledgeBase]

        B3[Action Interface<br/>IBusinessAction]

        B4[Config Interface<br/>IClientConfig]

        B5[Prompt Interface<br/>IPromptTemplate]
    end

    A2 --> B1
    A2 --> B2
    A2 --> B3
    A1 --> B4
    A2 --> B5

    subgraph CUSTOM_LAYER["✨ CAPA CUSTOMIZABLE - Por Cliente"]

        subgraph CLIENT_CONFIG["⚙️ CONFIGURACIÓN"]
            C1[config.yaml<br/>- Business name<br/>- WhatsApp credentials<br/>- LLM preferences<br/>- Feature flags<br/>- Integrations]
        end

        subgraph CONVERSATION_FLOWS["💬 FLUJOS CONVERSACIONALES"]
            D1[LangGraph Definitions<br/>flows/reservations.py<br/>flows/info_queries.py<br/>flows/complaints.py]

            D2[Intention Detector<br/>intentions.yaml<br/>Custom intentions<br/>Examples per intent]

            D3[Data Extractors<br/>extractors/reservation_data.py<br/>Custom entity schemas<br/>Validation rules]

            D4[Response Generators<br/>generators/confirmation.py<br/>Tone & style<br/>Templates]
        end

        subgraph KNOWLEDGE_BASE["📚 BASE DE CONOCIMIENTO"]
            E1[Documents<br/>knowledge/<br/>- menu.pdf<br/>- policies.txt<br/>- faq.md<br/>- products.json]

            E2[Embeddings Config<br/>qdrant_schema.yaml<br/>Collections<br/>Metadata structure]

            E3[RAG Strategy<br/>rag_config.yaml<br/>Search params<br/>Relevance thresholds]
        end

        subgraph BUSINESS_ACTIONS["🎯 ACCIONES DE NEGOCIO"]
            F1[External APIs<br/>actions/create_reservation.py<br/>actions/check_inventory.py<br/>actions/send_to_crm.py]

            F2[Validation Rules<br/>validators/availability.py<br/>validators/business_hours.py]

            F3[Webhooks<br/>webhooks/reservation_confirmed.py<br/>webhooks/payment_received.py]
        end

        subgraph PROMPTS_TEMPLATES["📝 PROMPTS Y PLANTILLAS"]
            G1[System Prompts<br/>prompts/system.txt<br/>prompts/agent_persona.txt]

            G2[Message Templates<br/>templates/greeting.txt<br/>templates/confirmation.txt<br/>templates/error.txt]

            G3[Analysis Prompts<br/>prompts/summarizer.txt<br/>prompts/analytics.txt]
        end
    end

    B1 --> D1
    B1 --> D2
    B1 --> D3
    B1 --> D4

    B2 --> E1
    B2 --> E2
    B2 --> E3

    B3 --> F1
    B3 --> F2
    B3 --> F3

    B4 --> C1

    B5 --> G1
    B5 --> G2
    B5 --> G3

    subgraph DEPLOYMENT["🚀 DEPLOYMENT PER CLIENT"]
        H1[Docker Compose<br/>Variables de entorno<br/>Client-specific]

        H2[Volume Mounts:<br/>/app/custom/<br/>└─ config/<br/>└─ flows/<br/>└─ knowledge/<br/>└─ actions/<br/>└─ prompts/]

        H3[Client Databases:<br/>PostgreSQL schema<br/>Qdrant collection<br/>Redis namespace]
    end

    C1 --> H1
    D1 --> H2
    E1 --> H2
    F1 --> H2
    G1 --> H2

    H1 --> H3
    H2 --> H3

    subgraph PLUGIN_SYSTEM["🔌 SISTEMA DE PLUGINS"]
        I1[Plugin Loader<br/>Carga dinámicamente<br/>custom modules]

        I2[Plugin Registry<br/>Registra handlers<br/>Valida interfaces]

        I3[Hot Reload<br/>Actualiza sin reiniciar<br/>sistema core]
    end

    H2 --> I1
    I1 --> I2
    I2 --> B1

    subgraph VALIDATION["✅ VALIDACIÓN DE CUSTOM CODE"]
        J1[Schema Validator<br/>Verifica estructura<br/>de archivos custom]

        J2[Interface Checker<br/>Valida implementaciones<br/>de interfaces]

        J3[Test Runner<br/>Ejecuta tests<br/>antes de deploy]

        J4[Sandbox Execution<br/>Aísla código custom<br/>del core]
    end

    I1 --> J1
    I1 --> J2
    I1 --> J3
    I2 --> J4

    style CORE_ENGINE fill:#ffe1e1
    style ABSTRACTION_LAYER fill:#fff4e1
    style CUSTOM_LAYER fill:#e1ffe1
    style DEPLOYMENT fill:#e1f5ff
    style VALIDATION fill:#f0e1ff
```

## Capa 4: Colas y Workers (Orquestación)

```mermaid
graph TD
    subgraph ENTRY_POINTS["📥 PUNTOS DE ENTRADA"]
        A1[FastAPI Webhook<br/>WhatsApp Text]
        A2[FastAPI Webhook<br/>WhatsApp Voice]
        A3[FastAPI WebSocket<br/>Phone Calls]
        A4[Eventos del Sistema<br/>Redis Pub/Sub]
        A5[Cron Scheduler<br/>Tareas Programadas]
    end

    subgraph QUEUE_LAYER["📬 CAPA DE COLAS - Redis"]
        B1[🔴 HIGH PRIORITY<br/>critical_queue]
        B2[🟡 MEDIUM PRIORITY<br/>standard_queue]
        B3[🟢 LOW PRIORITY<br/>background_queue]
        B4[⏰ DELAYED QUEUE<br/>scheduled_queue]
        B5[☠️ DEAD LETTER<br/>failed_queue]
    end

    A1 --> B2
    A2 --> B2
    A3 --> B1
    A4 --> B2
    A5 --> B4

    subgraph WORKERS_PROCESSING["⚙️ WORKERS - PROCESAMIENTO"]

        subgraph CORE_WORKERS["🎯 WORKERS CORE (Críticos)"]
            C1[Worker: Message Processor<br/>Cola: standard_queue<br/>Concurrency: 20<br/>Timeout: 30s]

            C2[Worker: Voice Processor<br/>Cola: standard_queue<br/>Concurrency: 10<br/>Timeout: 45s]

            C3[Worker: Realtime Handler<br/>Cola: critical_queue<br/>Concurrency: 5<br/>Timeout: 5s]
        end

        subgraph SENDING_WORKERS["📤 WORKERS ENVÍO"]
            D1[Worker: Send Text<br/>Cola: standard_queue<br/>Concurrency: 15<br/>Timeout: 10s]

            D2[Worker: Send Voice<br/>Cola: standard_queue<br/>Concurrency: 8<br/>Timeout: 15s]

            D3[Worker: Send Reminder<br/>Cola: scheduled_queue<br/>Concurrency: 5<br/>Timeout: 10s]
        end

        subgraph ANALYTICS_WORKERS["📊 WORKERS ANÁLISIS"]
            E1[Worker: Analytics L1<br/>Cola: background_queue<br/>Concurrency: 10<br/>Timeout: 5s]

            E2[Worker: Analytics L2<br/>Cola: background_queue<br/>Concurrency: 3<br/>Timeout: 60s]

            E3[Worker: Analytics L3<br/>Cola: background_queue<br/>Concurrency: 1<br/>Timeout: 300s]
        end

        subgraph UTILITY_WORKERS["🔧 WORKERS UTILIDAD"]
            F1[Worker: Context Summarizer<br/>Cola: background_queue<br/>Concurrency: 5<br/>Timeout: 30s]

            F2[Worker: RAG Indexer<br/>Cola: background_queue<br/>Concurrency: 2<br/>Timeout: 60s]

            F3[Worker: Auto Improvement<br/>Cola: background_queue<br/>Concurrency: 2<br/>Timeout: 45s]

            F4[Worker: Cleanup<br/>Cola: background_queue<br/>Concurrency: 1<br/>Timeout: 120s]
        end

    end

    B1 --> C3
    B2 --> C1
    B2 --> C2
    B2 --> D1
    B2 --> D2
    B4 --> D3
    B3 --> E1
    B3 --> E2
    B3 --> E3
    B3 --> F1
    B3 --> F2
    B3 --> F3
    B3 --> F4

    subgraph RETRY_STRATEGY["🔄 ESTRATEGIA DE REINTENTOS"]
        G1{Job<br/>Failed?}
        G2[Attempt Counter]
        G3{Attempts<br/>< Max?}
        G4[Exponential Backoff<br/>2^attempt * 1000ms]
        G5[Re-queue Job]
        G6[Move to DLQ]
    end

    C1 -.->|Error| G1
    C2 -.->|Error| G1
    D1 -.->|Error| G1
    D2 -.->|Error| G1

    G1 --> G2
    G2 --> G3
    G3 -->|Sí| G4
    G4 --> G5
    G5 --> B2
    G3 -->|No| G6
    G6 --> B5

    subgraph DLQ_MANAGEMENT["☠️ GESTIÓN DLQ"]
        H1[Worker: DLQ Inspector<br/>Revisa cada 1 hora]
        H2{Tipo de<br/>Error}
        H3[Error Temporal<br/>Servicio caído]
        H4[Error Permanente<br/>Bad data]
        H5[Re-queue a original]
        H6[Log + Alerta<br/>Requiere intervención]
    end

    B5 --> H1
    H1 --> H2
    H2 --> H3
    H2 --> H4
    H3 --> H5
    H5 --> B2
    H4 --> H6

    subgraph MONITORING["📈 MONITOREO Y SALUD"]
        I1[BullMQ Board<br/>Dashboard Web]
        I2[Métricas Prometheus]
        I3[Health Checks]
        I4[Alertas Slack/Email]
    end

    B1 -.->|Métricas| I2
    B2 -.->|Métricas| I2
    B3 -.->|Métricas| I2
    B5 -.->|Métricas| I2

    C1 -.->|Health| I3
    D1 -.->|Health| I3
    E1 -.->|Health| I3

    I2 --> I1
    I3 --> I4

    subgraph RATE_LIMITING["🚦 RATE LIMITING"]
        J1[Limiter: LLM API<br/>Max 100 req/min]
        J2[Limiter: WhatsApp API<br/>Max 80 msg/sec]
        J3[Limiter: STT/TTS<br/>Max 50 req/min]
        J4[Token Bucket<br/>Redis Counter]
    end

    C1 -.->|Check| J1
    C2 -.->|Check| J3
    D1 -.->|Check| J2
    D2 -.->|Check| J2

    J1 --> J4
    J2 --> J4
    J3 --> J4

    subgraph SCALING["📊 ESCALADO DINÁMICO"]
        K1[Queue Monitor]
        K2{Queue Size<br/>> Threshold?}
        K3[Spawn Worker<br/>Horizontal Scale]
        K4{Queue Size<br/>< Min?}
        K5[Kill Worker<br/>Scale Down]
    end

    B2 -.->|Size| K1
    K1 --> K2
    K2 -->|Sí| K3
    K3 -.->|New| C1
    K1 --> K4
    K4 -->|Sí| K5

    style CORE_WORKERS fill:#ffe1e1
    style SENDING_WORKERS fill:#e1ffe1
    style ANALYTICS_WORKERS fill:#fff4e1
    style UTILITY_WORKERS fill:#e1f5ff
    style DLQ_MANAGEMENT fill:#f0e1ff
```

## Capa 5: Motor de Analítica L1/L2/L3

```mermaid
graph TD
    subgraph TRIGGER["⚡ DISPARADORES"]
        A1[Evento:<br/>conversation.ended]
        A2[Cron Job<br/>Cada 6 horas]
        A3[Cron Job<br/>Diario/Semanal]
    end

    subgraph LEVEL_1["🚀 NIVEL 1: ANÁLISIS RÁPIDO - Clasificación"]
        B1[Worker Analytics L1]
        B2[Procesamiento Ligero<br/>~1-2 segundos]

        B3[Métricas Básicas:<br/>- Duración conversación<br/>- Número de mensajes<br/>- Tiempo de respuesta promedio]

        B4[LLM Rápido<br/>GPT-4o-mini o Haiku]

        B5[Clasificación:<br/>✅ success/failure<br/>😊 sentimiento: positivo/neutral/negativo<br/>🎯 objetivo_cumplido: sí/no<br/>⚠️ requiere_atencion: sí/no]

        B6{¿Relevante para<br/>análisis profundo?}

        B7[Criterios:<br/>- Conversación fallida<br/>- Sentimiento negativo<br/>- Usuario frustrado<br/>- >10 mensajes<br/>- Objetivo NO cumplido]
    end

    A1 --> B1
    B1 --> B2
    B2 --> B3
    B3 --> B4
    B4 --> B5
    B5 --> B6
    B6 -->|Cumple criterios| B7

    subgraph STORAGE_L1["💾 Almacenamiento L1"]
        C1[(PostgreSQL<br/>conversation_analytics_basic)]
        C2[Campos:<br/>- conversation_id<br/>- duration_seconds<br/>- message_count<br/>- sentiment<br/>- success<br/>- requires_deep_analysis<br/>- analyzed_at]
    end

    B5 --> C1
    B7 --> C1

    subgraph LEVEL_2["🔍 NIVEL 2: ANÁLISIS PROFUNDO - Calidad"]
        D1[Worker Analytics L2]
        D2[Procesamiento Intensivo<br/>~10-30 segundos]

        D3[LLM Potente<br/>GPT-4 o Opus]

        D4[Análisis Completo:]
        D5[✅ LO BUENO:<br/>- Respuestas precisas<br/>- Contexto mantenido<br/>- Empatía demostrada<br/>- Resolución eficiente]

        D6[❌ LO MALO:<br/>- Malentendidos<br/>- Información incorrecta<br/>- Falta de contexto<br/>- Repeticiones innecesarias<br/>- Timeout en respuestas]

        D7[🎯 IDENTIFICACIÓN:<br/>- Intenciones no detectadas<br/>- Datos mal extraídos<br/>- RAG no encontró info<br/>- Usuario abandonó flujo<br/>- Errores del agente]

        D8[📝 RECOMENDACIONES:<br/>- Mejoras al prompt<br/>- Documentos faltantes en RAG<br/>- Flujos a optimizar<br/>- Training data para fine-tune]
    end

    B7 -->|requires_deep_analysis = true| D1
    A2 -->|Procesa cola pendientes| D1

    D1 --> D2
    D2 --> D3
    D3 --> D4
    D4 --> D5
    D4 --> D6
    D4 --> D7
    D4 --> D8

    subgraph STORAGE_L2["💾 Almacenamiento L2"]
        E1[(PostgreSQL<br/>conversation_analytics_deep)]
        E2[Campos:<br/>- conversation_id<br/>- strengths JSON<br/>- weaknesses JSON<br/>- issues_detected JSON<br/>- recommendations JSON<br/>- quality_score 0-10<br/>- analyzed_at]

        E3[(PostgreSQL<br/>improvement_opportunities)]
        E4[Campos:<br/>- id<br/>- type: prompt/rag/flow/data<br/>- description<br/>- affected_conversations[]<br/>- priority: low/medium/high<br/>- status: pending/in_progress/done]
    end

    D5 --> E1
    D6 --> E1
    D7 --> E1
    D8 --> E1
    D8 --> E3

    subgraph LEVEL_3["🧠 NIVEL 3: META-ANÁLISIS - Patrones"]
        F1[Worker Analytics L3<br/>Meta-Analyzer]
        F2[Procesamiento Masivo<br/>~1-5 minutos]

        F3[Agregación de Datos:<br/>Últimas N conversaciones<br/>Agrupadas por período]

        F4[LLM Analítico<br/>GPT-4 con contexto extenso]

        F5[DETECCIÓN DE PATRONES:]

        F6[📊 TENDENCIAS:<br/>- Intenciones más comunes<br/>- Horarios pico de fallas<br/>- Temas recurrentes<br/>- Evolución de calidad]

        F7[🔁 PROBLEMAS RECURRENTES:<br/>- Mismo error en X conversaciones<br/>- Documentos faltantes comunes<br/>- Flujos que confunden usuarios<br/>- Preguntas sin respuesta]

        F8[💡 OPORTUNIDADES:<br/>- Nuevas intenciones emergentes<br/>- Áreas sin documentación<br/>- Automatizaciones posibles<br/>- Mejoras de UX]

        F9[⚠️ ALERTAS:<br/>- Degradación de calidad<br/>- Aumento de fallas<br/>- Sentimiento negativo creciente]

        F10[🎯 ACCIONABLES:<br/>- Priorizar mejoras<br/>- Actualizar base de conocimiento<br/>- Modificar flujos<br/>- Entrenar modelo]
    end

    A3 -->|Trigger periódico| F1
    E1 -->|Input: últimos 7 días| F1
    E3 -->|Input: mejoras pendientes| F1

    F1 --> F2
    F2 --> F3
    F3 --> F4
    F4 --> F5
    F5 --> F6
    F5 --> F7
    F5 --> F8
    F5 --> F9
    F5 --> F10

    subgraph STORAGE_L3["💾 Almacenamiento L3"]
        G1[(PostgreSQL<br/>pattern_analysis)]
        G2[Campos:<br/>- id<br/>- period_start/end<br/>- conversations_analyzed<br/>- patterns_detected JSON<br/>- trends JSON<br/>- alerts JSON<br/>- actionables JSON<br/>- analyzed_at]

        G3[(PostgreSQL<br/>system_improvements)]
        G4[Registro de cambios:<br/>- improvement_id<br/>- implemented_at<br/>- before_metrics<br/>- after_metrics<br/>- impact_score]
    end

    F6 --> G1
    F7 --> G1
    F8 --> G1
    F9 --> G1
    F10 --> G1
    F10 --> G3

    subgraph FEEDBACK_LOOP["🔄 RETROALIMENTACIÓN AL SISTEMA"]
        H1[Dashboard Monitoreo]
        H2[Sistema de Alertas<br/>Slack/Email]
        H3[Auto-mejora Agente]
        H4[Actualización RAG<br/>Nuevos documentos]
        H5[Refinamiento Prompts<br/>A/B Testing]
    end

    C1 -.->|Métricas en vivo| H1
    E1 -.->|Insights detallados| H1
    G1 -.->|Patrones y tendencias| H1

    F9 -.->|Alertas críticas| H2

    F10 -.->|Accionables| H3
    F10 -.->|Documentos faltantes| H4
    F10 -.->|Mejoras de prompt| H5

    style LEVEL_1 fill:#e1ffe1
    style LEVEL_2 fill:#fff4e1
    style LEVEL_3 fill:#ffe1e1
    style FEEDBACK_LOOP fill:#e1f5ff
```

## Capa 6: Orquestación de Agentes y Eventos

```mermaid
graph TD
    subgraph INPUT["📥 ENTRADA AL SISTEMA"]
        A[Mensaje Procesado<br/>texto/voz transcrita]
    end

    subgraph AGENT_ORCHESTRATION["🎭 ORQUESTACIÓN DE AGENTES - LangGraph"]

        subgraph STATE_STORE["💾 ALMACENAMIENTO DE ESTADO"]
            S1[(Redis<br/>Estado Volátil<br/>conversation_state)]
            S2[(PostgreSQL<br/>Estado Persistente<br/>reservations, orders)]
            S3[(Redis<br/>Contexto Temporal<br/>session_context)]
        end

        B[🎯 AGENTE 1:<br/>Detector de Intención]
        B -->|Clasifica| C{Intención<br/>Detectada}

        C -->|info_menu| D1[Ruta: Consulta]
        C -->|crear_reserva| D2[Ruta: Transacción]
        C -->|cancelar_orden| D3[Ruta: Modificación]
        C -->|saludo| D4[Ruta: Conversacional]

        D1 --> E[🎬 AGENTE 2:<br/>Orquestador]
        D2 --> E
        D3 --> E
        D4 --> E

        E -->|Lee| S1
        E -->|Lee| S2
        E -->|Lee| S3

        E -->|Decide siguiente paso| F{Tipo de<br/>Acción}

        F -->|Necesita info| G[🔍 AGENTE 3:<br/>Extractor]
        F -->|Necesita datos externos| H[🔌 Agente RAG/API]
        F -->|Listo para responder| I[💬 AGENTE 4:<br/>Generador Respuesta]

        G -->|Extrae slots| J[Datos extraídos:<br/>- nombre<br/>- fecha<br/>- cantidad personas]
        J -->|Actualiza| S2

        H -->|Consulta| K1[Qdrant RAG<br/>Buscar documentos]
        H -->|Consulta| K2[API Externa<br/>Disponibilidad, Inventario]

        K1 --> L[Información<br/>Recuperada]
        K2 --> L

        L -->|Actualiza contexto| S3
        L --> E

        J --> E
        E -->|Evalúa completitud| M{Estado<br/>Completo?}

        M -->|No, faltan datos| N[Genera pregunta<br/>de seguimiento]
        M -->|Sí, completo| O[Ejecuta acción<br/>crear reserva/orden]

        N --> I
        O -->|Persiste| S2
        O --> I

        I -->|Genera con LLM| P[OpenAI/Gemini<br/>Respuesta Natural]
    end

    subgraph EVENT_SYSTEM["⚡ SISTEMA DE EVENTOS"]
        Q[Event Bus<br/>Redis Pub/Sub]

        R1[📊 Evento:<br/>conversation.started]
        R2[🎯 Evento:<br/>intention.detected]
        R3[📝 Evento:<br/>data.extracted]
        R4[✅ Evento:<br/>reservation.created]
        R5[💬 Evento:<br/>response.generated]
        R6[🏁 Evento:<br/>conversation.ended]
        R7[⏰ Evento:<br/>reminder.scheduled]
    end

    A --> B
    B --> R2
    R2 --> Q

    G --> R3
    R3 --> Q

    O --> R4
    R4 --> Q
    R4 -->|Trigger| U[BullMQ<br/>send_reminder<br/>delayed job]

    I --> R5
    R5 --> Q

    P --> V[📤 OUTPUT<br/>Respuesta al usuario]

    Q -->|Subscribers| W1[Worker Analytics]
    Q -->|Subscribers| W2[Worker Logging]
    Q -->|Subscribers| W3[Worker Webhooks<br/>CRM/externos]

    W1 --> X[(PostgreSQL<br/>analytics)]

    style INPUT fill:#e1f5ff
    style AGENT_ORCHESTRATION fill:#f0e1ff
    style STATE_STORE fill:#f5f5f5
    style EVENT_SYSTEM fill:#ffe1e1
    style B fill:#fff4e1
    style E fill:#e1ffe1
    style G fill:#e1f5ff
    style I fill:#ffe1f0
```

## Capa 7: Datos y Logging (ETL & Pipeline)

```mermaid
graph TD
    subgraph DATA_SOURCES["📥 FUENTES DE DATOS"]
        A1[FastAPI Webhooks]
        A2[Workers BullMQ]
        A3[LangGraph Agents]
        A4[External APIs]
        A5[Analytics Engine]
    end

    subgraph LOGGING_LAYER["📝 CAPA DE LOGGING"]
        B1[Structured Logger<br/>Python logging + structlog]

        B2{Tipo de<br/>Evento}

        B3[Transactional Events<br/>Mensajes, Reservas]

        B4[Performance Metrics<br/>Latency, Throughput]

        B5[Business Events<br/>Conversiones, Fallos]

        B6[System Logs<br/>Errors, Warnings]
    end

    A1 --> B1
    A2 --> B1
    A3 --> B1
    A4 --> B1
    A5 --> B1

    B1 --> B2
    B2 --> B3
    B2 --> B4
    B2 --> B5
    B2 --> B6

    subgraph POSTGRESQL["💾 POSTGRESQL - OLTP"]
        C1[Datos Transaccionales<br/>HOT data]

        C2[Tables:<br/>- conversations active<br/>- messages últimos 30 días<br/>- reservations activas<br/>- users<br/>- conversation_state]

        C3[Características:<br/>✓ ACID transactions<br/>✓ Relaciones complejas<br/>✓ Updates frecuentes<br/>✓ Queries transaccionales]

        C4[Retención:<br/>30-90 días activos<br/>Luego → ClickHouse]
    end

    B3 --> C1
    C1 --> C2
    C2 --> C3
    C3 --> C4

    subgraph CLICKHOUSE["📊 CLICKHOUSE - OLAP"]
        D1[Datos Analíticos<br/>COLD data]

        D2[Tables:<br/>- messages_log ALL histórico<br/>- events_log ALL eventos<br/>- metrics_log performance<br/>- analytics_summary agregaciones<br/>- conversations_archived]

        D3[Características:<br/>✓ Inserts masivos<br/>✓ Queries analíticas rápidas<br/>✓ Compresión alta<br/>✓ Time-series optimizado]

        D4[Retención:<br/>Ilimitada<br/>Particionado por mes<br/>TTL configurable]
    end

    B4 --> D1
    B5 --> D1
    B6 --> D1

    D1 --> D2
    D2 --> D3
    D3 --> D4

    subgraph REDIS["⚡ REDIS - CACHE"]
        E1[Datos Temporales<br/>In-memory]

        E2[Structures:<br/>- session:* TTL 30min<br/>- burst_buffer:* TTL 5s<br/>- rate_limit:* TTL 1min<br/>- context_cache:* TTL 1h]

        E3[Características:<br/>✓ Velocidad extrema<br/>✓ Pub/Sub events<br/>✓ TTL automático<br/>✓ Estructuras complejas]
    end

    B1 --> E1
    E1 --> E2
    E2 --> E3

    subgraph ETL_PIPELINE["🔄 ETL PIPELINE"]
        F1[Cron Job Diario<br/>03:00 AM]

        F2[PostgreSQL → ClickHouse<br/>Migración de datos antiguos]

        F3[Transformaciones:<br/>- Agregar métricas<br/>- Calcular KPIs<br/>- Generar resúmenes]

        F4[Cleanup PostgreSQL<br/>Eliminar datos migrados]
    end

    C4 --> F1
    F1 --> F2
    F2 --> F3
    F3 --> D1
    F3 --> F4
    F4 --> C1

    subgraph REAL_TIME_PIPELINE["⚡ PIPELINE TIEMPO REAL"]
        G1[Kafka / Redis Streams<br/>Event Buffer]

        G2[Stream Processor<br/>Consume eventos]

        G3[Batch Aggregator<br/>Agrupa cada 10s]

        G4[Bulk Insert<br/>ClickHouse]
    end

    B4 --> G1
    B5 --> G1
    B6 --> G1

    G1 --> G2
    G2 --> G3
    G3 --> G4
    G4 --> D1

    subgraph QUERY_LAYER["🔍 CAPA DE CONSULTAS"]
        H1[FastAPI Analytics<br/>Endpoints]

        H2{Tipo de<br/>Query}

        H3[Real-time Queries<br/>< 100ms<br/>PostgreSQL]

        H4[Historical Queries<br/>< 1s<br/>ClickHouse]

        H5[Complex Analytics<br/>< 5s<br/>ClickHouse Materialized Views]
    end

    C1 -.->|Read| H1
    D1 -.->|Read| H1

    H1 --> H2
    H2 --> H3
    H2 --> H4
    H2 --> H5

    H3 --> C1
    H4 --> D1
    H5 --> D1

    subgraph DASHBOARDS["📈 DASHBOARDS Y REPORTES"]
        I1[Grafana<br/>Visualización]

        I2[Metabase / Superset<br/>Business Intelligence]

        I3[Custom Dashboards<br/>React + API]
    end

    H1 --> I1
    H1 --> I2
    H1 --> I3

    subgraph DATA_EXPORT["📤 EXPORTACIÓN"]
        J1[Data Warehouse<br/>BigQuery / Snowflake]

        J2[Data Lake<br/>S3 / Parquet files]

        J3[ML Pipeline<br/>Training data]
    end

    D1 -.->|Export| J1
    D1 -.->|Export| J2
    D1 -.->|Export| J3

    style POSTGRESQL fill:#e1f5ff
    style CLICKHOUSE fill:#ffe1e1
    style REDIS fill:#fff4e1
    style ETL_PIPELINE fill:#e1ffe1
    style REAL_TIME_PIPELINE fill:#f0e1ff
```

## Capa 8: Seguridad y Compliance

```mermaid
graph TD
    subgraph EXTERNAL["🌐 REQUESTS EXTERNOS"]
        A1[Usuario WhatsApp]
        A2[WhatsApp Cloud API<br/>Webhook]
        A3[Admin Dashboard]
        A4[External Integrations]
    end

    subgraph LAYER1["🛡️ CAPA 1 - PERIMETER SECURITY"]
        B1[Cloudflare / WAF<br/>DDoS Protection]

        B2[Rate Limiting Global<br/>IP-based<br/>Max 1000 req/min per IP]

        B3[Geo-blocking<br/>Block países sospechosos]

        B4[Bot Detection<br/>Challenge suspicious traffic]
    end

    A2 --> B1
    A3 --> B1
    A4 --> B1

    B1 --> B2
    B2 --> B3
    B3 --> B4

    subgraph LAYER2["🔑 CAPA 2 - AUTHENTICATION"]
        C1{Tipo de<br/>Request?}

        C2[WhatsApp Webhook<br/>Signature Verification]

        C3[Admin API<br/>JWT Token]

        C4[External API<br/>API Key + Secret]

        C5[Internal Services<br/>mTLS Certificates]
    end

    B4 --> C1

    C1 -->|Webhook| C2
    C1 -->|Admin| C3
    C1 -->|External| C4
    C1 -->|Internal| C5

    subgraph LAYER3["⚖️ CAPA 3 - AUTHORIZATION"]
        D1[RBAC<br/>Role-Based Access]

        D2[Roles:<br/>- admin<br/>- client_owner<br/>- developer<br/>- support]

        D3[Permissions:<br/>- read_conversations<br/>- modify_config<br/>- view_analytics<br/>- manage_users]

        D4{Usuario tiene<br/>permiso?}
    end

    C2 --> D1
    C3 --> D1
    C4 --> D1

    D1 --> D2
    D2 --> D3
    D3 --> D4

    subgraph LAYER4["🚦 CAPA 4 - RATE LIMITING"]
        E1[Multi-Level Rate Limits]

        E2[Nivel 1 - Global:<br/>10K req/min total]

        E3[Nivel 2 - Por Cliente:<br/>1K req/min por client_id]

        E4[Nivel 3 - Por Usuario:<br/>100 req/min por user_id]

        E5[Nivel 4 - Por Endpoint:<br/>Específico por ruta]

        E6[Redis Token Bucket<br/>Implementación]
    end

    D4 -->|✅ Autorizado| E1
    D4 -->|❌ No autorizado| Z1[403 Forbidden]

    E1 --> E2
    E2 --> E3
    E3 --> E4
    E4 --> E5
    E5 --> E6

    E6 -->|Rate exceeded| Z2[429 Too Many Requests]
    E6 -->|Within limit| F1[FastAPI Endpoint]

    subgraph LAYER5["🛡️ CAPA 5 - INPUT VALIDATION"]
        F1 --> G1[Request Validation]

        G1 --> G2[Schema Validation<br/>Pydantic models]

        G2 --> G3[Sanitization<br/>XSS prevention]

        G3 --> G4[Size Limits<br/>Max payload 10MB]

        G4 --> G5[Content-Type Check<br/>Accept JSON/form-data]
    end

    G5 -->|Invalid| Z3[400 Bad Request]
    G5 -->|Valid| H1[Business Logic]

    subgraph LAYER6["🧠 CAPA 6 - LLM SECURITY"]
        H1 --> I1[Prompt Injection Defense]

        I2[Input Sanitization:<br/>- Remove system commands<br/>- Escape special chars<br/>- Detect injection patterns]

        I3[Prompt Templating:<br/>- User input separado<br/>- No concatenación directa<br/>- Delimitadores claros]

        I4[Output Validation:<br/>- Verificar formato esperado<br/>- Detectar jailbreak attempts<br/>- Filter PII leakage]

        I5[Content Filtering:<br/>- Bloquear prompts maliciosos<br/>- Detectar intentos de extracción<br/>- Prevenir data exfiltration]
    end

    I1 --> I2
    I2 --> I3
    I3 --> I4
    I4 --> I5

    I5 -->|Suspicious| Z4[Block + Alert Security Team]
    I5 -->|Safe| J1[LLM Processing]

    subgraph LAYER7["🔒 CAPA 7 - DATA ENCRYPTION"]
        J1 --> K1[Encryption At Rest]

        K2[PostgreSQL:<br/>- Transparent Data Encryption TDE<br/>- Encrypted columns para PII<br/>- Encrypted backups]

        K3[ClickHouse:<br/>- Disk encryption<br/>- Encrypted backups]

        K4[Redis:<br/>- Encrypted persistence<br/>- TLS connections]

        K5[Secrets Management:<br/>- AWS Secrets Manager<br/>- HashiCorp Vault<br/>- Encrypted env vars]
    end

    K1 --> K2
    K1 --> K3
    K1 --> K4
    K1 --> K5

    subgraph LAYER8["🔐 CAPA 8 - ENCRYPTION IN TRANSIT"]
        L1[TLS 1.3 Everywhere]

        L2[External:<br/>- HTTPS only<br/>- Strong ciphers<br/>- HSTS enabled]

        L3[Internal:<br/>- mTLS between services<br/>- Certificate rotation<br/>- Private CA]

        L4[Third-party APIs:<br/>- Verify certificates<br/>- Pin public keys<br/>- Timeout configs]
    end

    K5 --> L1
    L1 --> L2
    L1 --> L3
    L1 --> L4

    subgraph LAYER9["📊 CAPA 9 - MONITORING & AUDITING"]
        M1[Security Monitoring]

        M2[Audit Logs:<br/>- All access attempts<br/>- Authentication events<br/>- Data modifications<br/>- Failed attempts]

        M3[Anomaly Detection:<br/>- Unusual access patterns<br/>- Spike in failures<br/>- Suspicious queries<br/>- Data exfiltration attempts]

        M4[SIEM Integration:<br/>- Centralized logging<br/>- Correlation rules<br/>- Alert escalation]

        M5[Incident Response:<br/>- Auto-block suspicious IPs<br/>- Revoke compromised tokens<br/>- Alert security team]
    end

    L4 --> M1
    M1 --> M2
    M2 --> M3
    M3 --> M4
    M4 --> M5

    M5 -->|Incident detected| Z5[Automated Response<br/>+ Human Review]
    M5 -->|Normal| N1[✅ Request Completed]

    subgraph DATA_PRIVACY["🔏 DATA PRIVACY & COMPLIANCE"]
        O1[PII Protection]
        O2[Data Masking:<br/>- Phones: +54***456<br/>- Emails: j***@domain.com<br/>- Names in logs: [REDACTED]]
        O3[Right to Delete:<br/>- User deletion API<br/>- Cascade to all DBs<br/>- Anonymization option]
        O4[Data Retention:<br/>- Auto-delete after TTL<br/>- Compliance with regulations<br/>- Audit trail preserved]
    end

    style LAYER1 fill:#ffe1e1
    style LAYER2 fill:#fff4e1
    style LAYER3 fill:#e1ffe1
    style LAYER4 fill:#e1f5ff
    style LAYER5 fill:#f0e1ff
    style LAYER6 fill:#ffe1f0
    style LAYER7 fill:#e1f5ff
    style LAYER8 fill:#ffe1e1
    style LAYER9 fill:#e1ffe1
```
