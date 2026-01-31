# Estructura del Backend (Layered Architecture)

Esta estructura sigue una arquitectura en capas, diseñada para separar estrictamente el **Motor Central (Core)** de la **Lógica de Negocio (Custom)**.

## Diagrama Conceptual

![Diagrama: backend_structure_diagrama_conceptual_1](./assets/backend_structure_diagrama_conceptual_1.png)

## Árbol de Directorios

```text
/app
├── pc/                      # PLATFORM CORE (La base del sistema)
│   ├── api/                 # Capa de Presentación (Entradas)
│   │   ├── v1/              # Endpoints del Sistema
│   │   └── webhooks/        # Entradas de Mensajería (WA, Calls)
│   │
│   ├── services/            # Capa de Lógica de Aplicación
│   │   ├── auth/            # Security & Rate Limiting (Layer 8)
│   │   ├── context/         # Context Engineer & Memory (Layer 2)
│   │   ├── analytics/       # Quality & Patterns (Layer 5)
│   │   └── queue/           # BullMQ Manager (Layer 4)
│   │
│   ├── workers/             # Capa de Procesamiento Asíncrono
│   │   ├── ingress.py       # Burst Protection
│   │   ├── processor.py     # LLM Orchestration
│   │   └── outbound.py      # Sending & Rate Limits
│   │
│   ├── infrastructure/      # Capa de Datos e Integraciones (Layer 7)
│   │   ├── database/        # Postgres, ClickHouse
│   │   ├── cache/           # Redis
│   │   ├── vector/          # Qdrant Client
│   │   └── external/        # WhatsApp API, Twilio Wrapper
│   │
│   └── interfaces/          # 🔀 LA FRONTERA (Contracts)
│       ├── i_agent.py       # Interfaz para agentes
│       ├── i_tool.py        # Interfaz para herramientas
│       └── i_event.py       # Interfaz para eventos
│
└── client/                  # CLIENT LOGIC (Lo que se personaliza)
    ├── config/              # Configuración YAML/JSON por entorno
    ├── rdb/                 # Relational DB Models (Tablas propias)
    │   ├── products.py
    │   └── orders.py
    │
    ├── vector/              # Definición de Colecciones RAG
    │   └── menu_collection.py
    │
    ├── graph/               # Definición de Agentes
    │   ├── main_graph.py    # El grafo de LangGraph
    │   ├── nodes/           # Nodos específicos
    │   └── edges/           # Lógica de transición
    │
    └── tools/               # Herramientas de Negocio
        ├── availability.py  # Consulta de disponibilidad
        └── booking.py       # Creación de reserva
```

## Detalles de Implementación

### 1. Separation of Concerns

- **`app/pc` (Platform Core)**: Aquí viven los componentes técnicos. Si cambiamos de Postgres a MySQL, solo tocamos aquí. Si cambiamos la versión de BullMQ, solo aquí. **Este código debería ser idéntico en todos los despliegues.**
- **`app/client`**: Aquí vive el negocio. Define _QUÉ_ hace el bot (vender pizzas, agendar citas), mientras el Core define _CÓMO_ se procesa el mensaje.

### 2. Dependency Injection

El Core no importa nada de Client directamente. El Core define interfaces (`interfaces/i_agent.py`) y carga el código del cliente dinámicamente al inicio (Plugin Pattern) o mediante inyección de dependencias en `main.py`.

### 3. Database Strategy

- **Tablas de Sistema** (Users, Auth, SystemLogs) viven en `pc/infrastructure/models`.
- **Tablas de Negocio** (Products, Reservations) viven en `client/rdb`.
- Alembic gestionará migraciones separadas o conjuntas, dependiendo de la preferencia de ops.
