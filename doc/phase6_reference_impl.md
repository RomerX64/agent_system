# Fase 6: Implementación de Referencia (Restaurant)

**Estado**: Completado ✅
**Fecha**: Enero 2026

## Resumen

En esta fase se implementó el primer caso de uso vertical completo del sistema: **Reservas de Restaurante**. El objetivo fue demostrar la capacidad de la arquitectura para alojar lógica de negocio específica ("Client Logic") sin modificar el núcleo de la plataforma ("Platform Core"), validando la integración entre Ingress, Colas, Workers y Agentes.

## Arquitectura Implementada

Se respetó estrictamente la separación de responsabilidades definida en las fases anteriores.

### 1. Client Logic (`app/client`)

Aquí reside toda la lógica específica del negocio de restaurante:

- **Modelos de Datos (`app/client/rdb/models.py`)**:
  - `Table`: Define la capacidad y ubicación de las mesas.
  - `Reservation`: Gestiona las reservas, estados y relación con mesas.
  - _Integración_: Heredan de `Base` de la infraestructura core, permitiendo usar el mismo pool de conexiones.

- **Herramientas (`app/client/tools/reservation_tools.py`)**:
  - `check_availability`: Consulta disponibilidad basada en reglas de negocio (superposición de horarios, capacidad).
  - `create_reservation`: Transacción atómica para reservar una mesa.
  - `get_my_reservations`: Consulta simple para el usuario.
  - `cancel_reservation`: Gestión de estados.

- **Agente (`app/client/graph/agent.py`)**:
  - `RestaurantAgent`: Un agente basado en LangChain (`gpt-4o-mini`) equipado con las herramientas anteriores.
  - _Registro_: Se auto-registra en el `AgentRegistry` al importarse, haciéndose disponible para el Core.

### 2. Core Integration (`app/pc`)

Se activaron las "cañerías" necesarias para procesar mensajes reales:

- **Ingress Queue**: El endpoint `POST /api/v1/ingress/generic` ahora publica eventos en la cola `processing_queue` (BullMQ/Arq).
- **Processing Worker (`app/pc/workers/processing.py`)**: Se implementó el consumidor de la cola que:
  1. Recibe el payload del mensaje.
  2. Obtiene el agente correspondiente (actualmente _hardcoded_ a `restaurant_agent` para la demo).
  3. Ejecuta el agente con el contexto del usuario.
  4. Loguea la respuesta (simulando envío).

### 3. Datos y RAG

- **Script de Semilla (`scripts/seed_restaurant_data.py`)**:
  - Genera 5 mesas con diferentes capacidades.
  - Ingesta un menú de ejemplo (Pizza, Vegan Burger, etc.) en **Qdrant**.
  - Permite probar capacidades RAG (ej: "¿Qué platos veganos tienen?").

## Flujo de Trabajo (End-to-End)

1.  **Usuario** envía mensaje vía Webhook (API).
2.  **API** valida y encola en Redis (`critical_queue` o `standard`).
3.  **Worker** toma el trabajo, instancia el `RestaurantAgent`.
4.  **Agente**:
    - Consulta **Qdrant** si es una pregunta sobre el menú.
    - Ejecuta **Tools (SQL)** si es una solicitud de reserva.
5.  **Respuesta** se genera y se registra en logs.

## Guía de Verificación

Para probar esta implementación de referencia:

1.  **Poblar Datos**:

    ```bash
    # (Desde Windows/Git Bash, apuntando al docker local)
    DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/agent_system \
    QDRANT_HOST=localhost \
    ./.venv/Scripts/python -m scripts.seed_restaurant_data
    ```

2.  **Probar Flujo**:
    Enviar un POST a `http://localhost:8000/api/v1/ingress/generic` con:

    ```json
    {
      "message_id": "demo-1",
      "sender_id": "tester",
      "channel_type": "web",
      "content_type": "text",
      "content": "Quiero reservar una mesa para 2 personas para mañana a las 20:00"
    }
    ```

3.  **Ver Resultado**:
    Revisar los logs del contenedor `worker` o la salida de la consola.

## Siguientes Pasos

Con la referencia vertical completada, el sistema está probado y listo para comenzar a expandir la lógica de negocio o implementar canales reales (WhatsApp API).
