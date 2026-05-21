import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.security import decode_token
from app.websocket.manager import ws_manager

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    org_id: str = Query(...),
):
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            await websocket.close(code=4001)
            return
        if payload.get("org_id") != org_id:
            await websocket.close(code=4003)
            return
    except ValueError:
        await websocket.close(code=4001)
        return

    org_uuid = UUID(org_id)
    await ws_manager.connect(websocket, org_uuid)

    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                continue

            msg_type = msg.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
            elif msg_type == "subscribe":
                channel = msg.get("channel", "events")
                await ws_manager.subscribe(websocket, org_uuid, channel)
            elif msg_type == "pong":
                pass
            else:
                await websocket.send_json(
                    {"type": "error", "message": f"Unknown type: {msg_type}"}
                )
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket, org_uuid)
    except Exception:
        await ws_manager.disconnect(websocket, org_uuid)


async def heartbeat_task():
    while True:
        await asyncio.sleep(30)
        for org_key, connections in list(ws_manager.active.items()):
            for ws in list(connections):
                try:
                    await ws_manager.send_ping(ws)
                except Exception:
                    pass
