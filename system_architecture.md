# Documentación de Arquitectura y Flujos

Esta documentación describe el flujo completo del sistema, la arquitectura de alto nivel y el manejo de múltiples canales.

## Flujo Detallado de Procesamiento

```mermaid
graph TD
    subgraph USER["👤 USUARIO"]
        U1[Usuario WhatsApp<br/>Envía mensaje]
    end

    U1 --> S1

    subgraph SECURITY_LAYER["🛡️ SEGURIDAD PERIMETRAL"]
        S1[Cloudflare WAF<br/>DDoS Protection]
        S2[Rate Limit Global<br/>10K req/min]
        S3[Geo-blocking]
    end

    S1 --> S2 --> S3

    subgraph ENTRY_POINT["📥 PUNTO DE ENTRADA"]
        E1[FastAPI Webhook<br/>/webhook/whatsapp]

        E2[Validaciones:<br/>✓ Signature WhatsApp<br/>✓ Rate Limit Cliente<br/>✓ Schema validation]

        E3[Burst Detector<br/>Time window 2s]

        E4{Mensajes<br/>consecutivos?}

        E5[Buffer Redis<br/>Acumula mensajes]

        E6[Consolida en<br/>mensaje único]

        E7[Guarda en PostgreSQL<br/>messages tabla]
    end

    S3 --> E1
    E1 --> E2
    E2 --> E3
    E3 --> E4

    E4 -->|No| E7
    E4 -->|Sí| E5
    E5 -->|Timer expira| E6
    E6 --> E7

    subgraph QUEUEING["📬 ENCOLAMIENTO"]
        Q1[BullMQ<br/>standard_queue]
        Q2[Job ID generado<br/>Priority asignada]
    end

    E7 --> Q1
    Q1 --> Q2

    subgraph WORKER_PROCESSING["⚙️ WORKER PROCESSING"]
        W1[Message Processor Worker<br/>Consume job]

        W2[Context Engineer<br/>Prepara contexto]

        W3{Tokens<br/>totales?}

        W4[Estrategia:<br/>Contexto Completo]

        W5[Estrategia:<br/>Resumen Progresivo]

        W6[Estrategia:<br/>Resumen Agresivo]

        W7[Genera resumen<br/>con LLM]

        W8[Contexto Final:<br/>- Messages<br/>- Summary<br/>- State]
    end

    Q2 --> W1
    W1 --> W2

    W2 --> W3
    W3 -->|<4K| W4
    W3 -->|4-8K| W5
    W3 -->|>8K| W6

    W5 --> W7
    W6 --> W7
    W7 --> W8
    W4 --> W8

    subgraph AGENTS["🧠 SISTEMA DE AGENTES - LangGraph"]
        A1[Agente 1:<br/>Detector Intención]

        A2[Detecta:<br/>crear_reserva,<br/>info_menu, etc]

        A3[Agente 2:<br/>Orquestador]

        A4{Qué hacer?}

        A5[Agente 3:<br/>Extractor Datos]

        A6[Extrae:<br/>nombre, fecha,<br/>hora, personas]

        A7[RAG Query]

        A8[Qdrant<br/>Vector Search]

        A9[Documentos<br/>relevantes]

        A10{Datos<br/>completos?}

        A11[Agente 4:<br/>Generador]

        A12[Genera pregunta<br/>seguimiento]

        A13[Acción Negocio:<br/>Crear Reserva]

        A14[API Externa<br/>Sistema Reservas]

        A15[Genera confirmación]
    end

    W8 --> A1
    A1 --> A2
    A2 --> A3
    A3 --> A4

    A4 -->|Necesita datos| A5
    A4 -->|Necesita info| A7

    A5 --> A6
    A6 --> A3

    A7 --> A8
    A8 --> A9
    A9 --> A3

    A3 --> A10

    A10 -->|No| A11
    A10 -->|Sí| A13

    A11 --> A12

    A13 --> A14
    A14 --> A15

    subgraph LLM_LAYER["🤖 CAPA LLM + FALLBACKS"]
        L1[Input Sanitization<br/>Anti-injection]

        L2[Prompt Assembly<br/>Con delimitadores]

        L3{LLM Call}

        L4[OpenAI GPT-4<br/>Primary]

        L5{Success?}

        L6[✅ Respuesta<br/>generada]

        L7[❌ Error/Timeout]

        L8[Envía mensaje inmediato:<br/>Déjame revisar...]

        L9[Fallback 1:<br/>Gemini Pro]

        L10[Fallback 2:<br/>GPT-4o-mini]

        L11{Success?}

        L12[Output Validation<br/>Anti-leakage]

        L13{Válido?}
    end

    A12 --> L1
    A15 --> L1

    L1 --> L2
    L2 --> L3
    L3 --> L4

    L4 --> L5
    L5 -->|Sí| L6
    L5 -->|No| L7

    L7 --> L8
    L8 --> L9

    L9 --> L11
    L10 --> L11

    L11 -->|Sí| L6
    L11 -->|No| ERR1[Error definitivo<br/>Mensaje al usuario]

    L6 --> L12
    L12 --> L13

    L13 -->|No| L7
    L13 -->|Sí| P1

    subgraph PERSISTENCE["💾 PERSISTENCIA"]
        P1[Guarda respuesta<br/>PostgreSQL]

        P2[Actualiza estados:<br/>- conversation_state<br/>- reservation_state]

        P3[Log a ClickHouse:<br/>- messages_log<br/>- events_log<br/>- metrics_log]
    end

    P1 --> P2
    P2 --> P3

    subgraph EVENTS["⚡ SISTEMA DE EVENTOS"]
        EV1[Redis Pub/Sub]

        EV2[Emit:<br/>message.processed]

        EV3[Subscribers:<br/>- Analytics L1<br/>- Logging<br/>- Webhooks externos]
    end

    P3 --> EV1
    EV1 --> EV2
    EV2 --> EV3

    subgraph SEND_QUEUE["📤 COLA DE ENVÍO"]
        SQ1[Encola en<br/>send_text_queue]

        SQ2[Send Text Worker<br/>Consume]

        SQ3[Rate Limit Check<br/>WhatsApp API]

        SQ4{Límite OK?}

        SQ5[Espera recarga<br/>Token bucket]

        SQ6[WhatsApp Cloud API<br/>Envía mensaje]

        SQ7{Success?}
    end

    P3 --> SQ1
    SQ1 --> SQ2
    SQ2 --> SQ3
    SQ3 --> SQ4

    SQ4 -->|No| SQ5
    SQ4 -->|Sí| SQ6
    SQ5 --> SQ4

    SQ6 --> SQ7
    SQ7 -->|No| RETRY[Retry con<br/>backoff exponencial]
    SQ7 -->|Sí| SQ8[Actualiza<br/>message.sent_at]

    RETRY --> SQ6

    SQ8 --> U2[Usuario recibe<br/>respuesta]

    subgraph ANALYTICS["📊 ANÁLISIS POST-CONVERSACIÓN"]
        AN1{Conversación<br/>terminó?}

        AN2[Analytics L1<br/>Análisis Rápido]

        AN3[Métricas básicas<br/>+ Sentimiento]

        AN4{Requiere<br/>análisis profundo?}

        AN5[Analytics L2<br/>Análisis Profundo]

        AN6[Identifica:<br/>- Fortalezas<br/>- Debilidades<br/>- Mejoras]

        AN7[Cron Diario<br/>Analytics L3]

        AN8[Meta-análisis<br/>Patrones]

        AN9[Auto-mejoras<br/>Worker]

        AN10[Aplica cambios<br/>automáticos]
    end

    EV3 --> AN1
    AN1 -->|Sí| AN2
    AN2 --> AN3
    AN3 --> AN4

    AN4 -->|Sí| AN5
    AN5 --> AN6

    AN7 --> AN8
    AN8 --> AN9
    AN9 --> AN10

    subgraph PROACTIVE["⏰ MENSAJES PROACTIVOS"]
        PR1{Se creó<br/>reserva?}

        PR2[Calcula delay<br/>24h antes]

        PR3[BullMQ<br/>Delayed Job]

        PR4[Worker Reminder<br/>ejecuta]

        PR5[Valida reserva<br/>aún activa]

        PR6{Activa?}

        PR7[Envía recordatorio]
    end

    A14 --> PR1
    PR1 -->|Sí| PR2
    PR2 --> PR3
    PR3 --> PR4
    PR4 --> PR5
    PR5 --> PR6
    PR6 -->|Sí| PR7
    PR6 -->|No| PR8[Descarta job]

    PR7 --> SQ1

    subgraph MONITORING["📈 MONITOREO"]
        M1[Grafana Dashboards]
        M2[Fuentes:<br/>- PostgreSQL<br/>- ClickHouse<br/>- Redis<br/>- Prometheus]
        M3[Métricas:<br/>- Throughput<br/>- Latency<br/>- Success Rate<br/>- Queue Size<br/>- LLM Usage]
        M4[Alertas:<br/>Slack/Email/PagerDuty]
    end

    P3 -.->|Metrics| M2
    SQ8 -.->|Metrics| M2
    M2 --> M1
    M2 --> M3
    M3 --> M4

    style SECURITY_LAYER fill:#ffe1e1
    style ENTRY_POINT fill:#e1f5ff
    style WORKER_PROCESSING fill:#fff4e1
    style AGENTS fill:#f0e1ff
    style LLM_LAYER fill:#ffe1f0
    style PERSISTENCE fill:#e1ffe1
    style ANALYTICS fill:#fff4e1
    style MONITORING fill:#e1f5ff
```

## Arquitectura de Sistema

```mermaid
graph TB
    subgraph EXTERNAL["🌐 MUNDO EXTERIOR"]
        EXT1[Usuarios WhatsApp]
        EXT2[WhatsApp Cloud API]
        EXT3[Admin Dashboard]
        EXT4[APIs Externas<br/>Reservas/CRM/Pagos]
    end

    subgraph EDGE_SECURITY["🛡️ CAPA DE SEGURIDAD"]
        SEC1[Cloudflare WAF]
        SEC2[Rate Limiting<br/>Multi-nivel]
        SEC3[Authentication<br/>JWT/API Keys/mTLS]
        SEC4[Authorization<br/>RBAC]
    end

    EXT1 --> EXT2
    EXT2 --> SEC1
    EXT3 --> SEC1
    EXT4 --> SEC1

    SEC1 --> SEC2
    SEC2 --> SEC3
    SEC3 --> SEC4

    subgraph API_LAYER["🚀 CAPA API"]
        API1[FastAPI<br/>Webhooks + Admin API]
        API2[Burst Detector<br/>Consolida mensajes]
        API3[Input Validation<br/>Anti-injection]
    end

    SEC4 --> API1
    API1 --> API2
    API2 --> API3

    subgraph ORCHESTRATION["📬 ORQUESTACIÓN"]
        ORC1[BullMQ Queues:<br/>- critical_queue<br/>- standard_queue<br/>- background_queue<br/>- scheduled_queue]

        ORC2[Redis<br/>Event Bus<br/>Pub/Sub]

        ORC3[20+ Workers<br/>Procesamiento Paralelo]
    end

    API3 --> ORC1
    API3 --> ORC2
    ORC1 --> ORC3

    subgraph CORE_ENGINE["🧠 MOTOR INTELIGENTE"]
        CORE1[Context Engineer<br/>Gestión de Memoria]

        CORE2[LangGraph Agents:<br/>1. Detector Intención<br/>2. Orquestador<br/>3. Extractor Datos<br/>4. Generador Respuesta]

        CORE3[Failure Manager<br/>Fallbacks + Retry]

        CORE4[Custom Business Logic<br/>Flujos por Cliente]
    end

    ORC3 --> CORE1
    CORE1 --> CORE2
    CORE2 --> CORE4

    subgraph AI_SERVICES["🤖 SERVICIOS IA"]
        AI1[LLM Pool:<br/>- OpenAI GPT-4<br/>- Gemini Pro<br/>- GPT-4o-mini<br/>- Claude Haiku]

        AI2[Qdrant<br/>Vector Store RAG]

        AI3[OpenAI Whisper<br/>STT]

        AI4[OpenAI/ElevenLabs<br/>TTS]

        AI5[Rate Limiter<br/>Token Bucket]
    end

    CORE2 --> CORE3
    CORE3 --> AI5
    AI5 --> AI1
    CORE2 --> AI2
    API2 --> AI3
    CORE2 --> AI4

    subgraph DATA_LAYER["💾 CAPA DE DATOS"]
        DATA1[PostgreSQL<br/>OLTP - Hot Data<br/>30 días activos]

        DATA2[ClickHouse<br/>OLAP - Cold Data<br/>Históricos + Analytics]

        DATA3[Redis<br/>Cache + Sessions<br/>TTL corto]

        DATA4[Qdrant<br/>Embeddings<br/>Knowledge Base]

        DATA5[S3/CDN<br/>Audio Files<br/>Media Storage]
    end

    CORE1 <--> DATA1
    CORE1 <--> DATA3
    CORE2 <--> DATA1
    ORC2 --> DATA2
    AI2 <--> DATA4
    AI3 --> DATA5
    AI4 --> DATA5

    subgraph ETL["🔄 ETL & PROCESAMIENTO"]
        ETL1[Cron Diario 03:00<br/>PostgreSQL → ClickHouse]

        ETL2[Stream Processor<br/>Real-time to ClickHouse]

        ETL3[RAG Indexer<br/>Documentos → Qdrant]
    end

    DATA1 --> ETL1
    ETL1 --> DATA2
    ORC2 --> ETL2
    ETL2 --> DATA2
    CORE4 --> ETL3
    ETL3 --> DATA4

    subgraph ANALYTICS_ENGINE["📊 MOTOR DE ANÁLISIS"]
        ANA1[Analytics L1<br/>Rápido - Cada conversación]

        ANA2[Analytics L2<br/>Profundo - Bajo demanda]

        ANA3[Analytics L3<br/>Patrones - Diario]

        ANA4[Auto-Improvement<br/>Aplica mejoras]
    end

    ORC2 --> ANA1
    ANA1 --> ANA2
    ANA3 --> ANA4
    ANA4 --> CORE4

    DATA2 --> ANA3

    subgraph MONITORING["📈 MONITOREO & OBSERVABILIDAD"]
        MON1[Grafana<br/>Dashboards]

        MON2[Prometheus<br/>Metrics]

        MON3[Alerting<br/>Slack/Email/PagerDuty]

        MON4[Audit Logs<br/>Security Events]
    end

    ORC3 -.->|Metrics| MON2
    DATA1 -.->|Metrics| MON2
    DATA2 -.->|Metrics| MON2
    AI1 -.->|Metrics| MON2

    MON2 --> MON1
    MON2 --> MON3
    SEC4 --> MON4

    subgraph OUTBOUND["📤 SALIDA"]
        OUT1[Send Workers<br/>WhatsApp API]

        OUT2[Webhook Dispatcher<br/>External Systems]

        OUT3[Proactive Reminders<br/>Delayed Jobs]
    end

    ORC3 --> OUT1
    ORC3 --> OUT2
    ORC3 --> OUT3

    OUT1 --> EXT2
    OUT2 --> EXT4
    OUT3 --> OUT1

    subgraph DEPLOYMENT["🚀 DEPLOYMENT"]
        DEP1[Docker Compose<br/>Por Cliente]

        DEP2[Core Image<br/>Inmutable]

        DEP3[Custom Volume<br/>/app/custom/]

        DEP4[Secrets Manager<br/>AWS/Vault]
    end

    DEP1 --> DEP2
    DEP1 --> DEP3
    DEP1 --> DEP4

    DEP2 -.->|Ejecuta| API1
    DEP2 -.->|Ejecuta| ORC3
    DEP3 -.->|Configura| CORE4
    DEP4 -.->|Provee secrets| API1

    style EDGE_SECURITY fill:#ffe1e1
    style API_LAYER fill:#e1f5ff
    style CORE_ENGINE fill:#f0e1ff
    style AI_SERVICES fill:#ffe1f0
    style DATA_LAYER fill:#e1ffe1
    style ANALYTICS_ENGINE fill:#fff4e1
    style MONITORING fill:#e1f5ff
```

## Flujo Simplificado (Input -> Output)

```mermaid
graph LR
    subgraph INPUT["📥 INPUT"]
        I1[Mensaje<br/>Usuario]
    end

    subgraph SECURITY["🛡️"]
        S1[WAF +<br/>Auth +<br/>Rate Limit]
    end

    subgraph INGESTION["📨"]
        IN1[FastAPI<br/>Webhook]
        IN2[Burst<br/>Detector]
        IN3[PostgreSQL<br/>Save]
    end

    subgraph QUEUE["📬"]
        Q1[BullMQ<br/>Enqueue]
    end

    subgraph PROCESSING["⚙️"]
        P1[Worker<br/>Consume]
        P2[Context<br/>Engineer]
        P3[LangGraph<br/>Agents]
    end

    subgraph AI["🤖"]
        A1[Qdrant<br/>RAG]
        A2[LLM Pool<br/>OpenAI/Gemini]
        A3[Fallbacks]
    end

    subgraph STORAGE["💾"]
        ST1[PostgreSQL<br/>Transactional]
        ST2[ClickHouse<br/>Analytics]
        ST3[Redis<br/>Cache]
    end

    subgraph ANALYTICS["📊"]
        AN1[Analytics<br/>L1/L2/L3]
        AN2[Patterns<br/>Detection]
        AN3[Auto<br/>Improve]
    end

    subgraph OUTPUT["📤"]
        O1[Send<br/>Worker]
        O2[WhatsApp<br/>API]
        O3[Mensaje<br/>Usuario]
    end

    subgraph MONITORING["📈"]
        M1[Grafana<br/>Dashboards]
        M2[Alertas]
    end

    I1 --> S1
    S1 --> IN1
    IN1 --> IN2
    IN2 --> IN3
    IN3 --> Q1

    Q1 --> P1
    P1 --> P2
    P2 --> P3

    P3 --> A1
    P3 --> A2
    A2 --> A3

    P2 <--> ST3
    P3 <--> ST1
    P3 --> ST2

    ST1 --> AN1
    ST2 --> AN1
    AN1 --> AN2
    AN2 --> AN3
    AN3 -.->|Mejoras| P3

    P3 --> O1
    O1 --> O2
    O2 --> O3

    ST1 -.->|Metrics| M1
    ST2 -.->|Metrics| M1
    P1 -.->|Metrics| M1
    M1 --> M2

    style SECURITY fill:#ffe1e1
    style AI fill:#ffe1f0
    style STORAGE fill:#e1ffe1
    style ANALYTICS fill:#fff4e1
    style MONITORING fill:#e1f5ff
```

## Manejo de Canales (Texto, Voz, Calls)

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
