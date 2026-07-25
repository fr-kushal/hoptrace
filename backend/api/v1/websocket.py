"""HopTrace WebSocket API — Real-time pipeline streaming."""
from __future__ import annotations
import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.core.logging import get_logger
from ai_engine.pipeline import PipelineConfig, ResearchPipeline

logger = get_logger(__name__)
router = APIRouter()


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self) -> None:
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)

    async def send_json(self, ws: WebSocket, data: dict) -> None:
        try:
            await ws.send_text(json.dumps(data))
        except Exception:
            self.disconnect(ws)

    async def broadcast(self, data: dict) -> None:
        for ws in list(self.active):
            await self.send_json(ws, data)


manager = ConnectionManager()


@router.websocket("/pipeline")
async def pipeline_websocket(ws: WebSocket) -> None:
    """WebSocket endpoint for real-time pipeline execution streaming."""
    await manager.connect(ws)
    logger.info("websocket_connected", client=str(ws.client))

    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "run_pipeline":
                question = msg.get("question", "")
                provider = msg.get("provider", None)

                if not question:
                    await manager.send_json(ws, {"type": "error", "message": "Question required"})
                    continue

                config = PipelineConfig(provider_name=provider)
                pipeline = ResearchPipeline(config=config)

                async for event in pipeline.stream_run(question=question):
                    await manager.send_json(ws, {"type": "pipeline_event", "data": event})

                await manager.send_json(ws, {"type": "done"})

            elif msg.get("type") == "ping":
                await manager.send_json(ws, {"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect(ws)
        logger.info("websocket_disconnected")
    except Exception as exc:
        logger.error("websocket_error", error=str(exc))
        try:
            await manager.send_json(ws, {"type": "error", "message": str(exc)})
        except Exception:
            pass
        manager.disconnect(ws)


@router.websocket("/monitor")
async def monitor_websocket(ws: WebSocket) -> None:
    """WebSocket endpoint for system monitoring updates."""
    await manager.connect(ws)
    try:
        while True:
            import psutil
            from backend.core.database import check_database_connection
            from backend.core.redis_client import check_redis_connection

            metrics = {
                "type": "system_metrics",
                "cpu_percent": psutil.cpu_percent(),
                "memory_percent": psutil.virtual_memory().percent,
                "db_status": await check_database_connection(),
                "redis_status": await check_redis_connection(),
            }
            await manager.send_json(ws, metrics)
            await asyncio.sleep(5)
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception as exc:
        logger.error("monitor_ws_error", error=str(exc))
        manager.disconnect(ws)
