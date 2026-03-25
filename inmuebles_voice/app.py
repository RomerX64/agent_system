import asyncio
import json
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from voice_pipeline_inmuebles import VoicePipeline, SearchParams, PropertyDraft
from seed import buscar_inmuebles

app = FastAPI(title="Inmuebles Voice Search & Register")

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                print(f"Error broadcasting to client: {e}")

manager = ConnectionManager()
pipeline_task = None
pipeline_instance = None


async def on_search_params(params: SearchParams):
    """Callback invocado por el pipeline cuando detecta intención SEARCH."""
    params_dict = params.to_dict()
    # Buscar en seed
    resultados = buscar_inmuebles(params_dict) if params.completo else []

    payload = {
        "type": "search_update",
        "params": params_dict,
        "completo": params.completo,
        "confianza": params.confianza,
        "campos_faltantes": params.campos_faltantes,
        "resultados_seed": resultados
    }
    await manager.broadcast(json.dumps(payload))


async def on_draft_update(draft: PropertyDraft):
    """Callback invocado por el pipeline cuando detecta intención REGISTER."""
    draft_dict = draft.to_dict()

    payload = {
        "type": "draft_update",
        "draft": draft_dict,
        "listo_publicar": draft.listo_publicar,
        "completitud": draft.completitud,
        "campos_faltantes": draft.campos_faltantes
    }
    await manager.broadcast(json.dumps(payload))


async def start_pipeline():
    global pipeline_instance
    pipeline_instance = VoicePipeline(
        on_search_params=on_search_params,
        on_draft_update=on_draft_update
    )
    print("Iniciando pipeline en background...")
    try:
        await pipeline_instance.run()
    except Exception as e:
         print(f"Error en pipeline: {e}")

@app.on_event("startup")
async def startup_event():
    # Iniciamos el pipeline de voz al arrancar el server web
    global pipeline_task
    pipeline_task = asyncio.create_task(start_pipeline())

@app.on_event("shutdown")
async def shutdown_event():
    global pipeline_task, pipeline_instance
    print("Deteniendo pipeline...")
    if pipeline_instance:
         await pipeline_instance.stop()
    if pipeline_task:
        pipeline_task.cancel()


@app.get("/")
async def get():
    with open("templates/index.html", "r", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(html)

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Mantener conexión viva
            data = await websocket.receive_text()
            print(f"WS Client dice: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
