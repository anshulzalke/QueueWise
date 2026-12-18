import uuid

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import decode_access_token
from app.models import Business, QueueToken, Service, User
from app.realtime.manager import ws_manager
from app.services.presenter import build_public_token_out

ws_router = APIRouter(tags=["WebSockets"])


@ws_router.websocket("/ws/track/{public_tracking_id}")
async def websocket_track_token(websocket: WebSocket, public_tracking_id: uuid.UUID) -> None:
    room = f"track:{public_tracking_id}"
    await ws_manager.connect(room, websocket)
    try:
        async with AsyncSessionLocal() as db:
            tok_res = await db.execute(
                select(QueueToken).where(QueueToken.public_tracking_id == public_tracking_id)
            )
            token = tok_res.scalar_one_or_none()
            if token is None:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return
            biz_res = await db.execute(select(Business).where(Business.id == token.business_id))
            svc_res = await db.execute(select(Service).where(Service.id == token.service_id))
            payload = await build_public_token_out(
                db, token, biz_res.scalar_one(), svc_res.scalar_one()
            )
            await websocket.send_json(
                {"event": "token.updated", "data": payload.model_dump(mode="json")}
            )

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(room, websocket)


@ws_router.websocket("/ws/display/{business_slug}")
async def websocket_display_screen(websocket: WebSocket, business_slug: str) -> None:
    room = f"display:{business_slug}"
    await ws_manager.connect(room, websocket)
    try:
        await websocket.send_json({"event": "display.connected", "business_slug": business_slug})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(room, websocket)


@ws_router.websocket("/ws/staff")
async def websocket_staff_console(
    websocket: WebSocket,
    token: str = Query(...),
) -> None:
    payload = decode_access_token(token)
    if payload is None or payload.get("sub") is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        user_id = int(payload["sub"])
    except ValueError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(User).where(User.id == user_id))
        user = res.scalar_one_or_none()
        if user is None or not user.is_active:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        business_id = user.business_id

    room = f"staff:{business_id}"
    await ws_manager.connect(room, websocket)
    try:
        await websocket.send_json({"event": "staff.connected", "business_id": business_id})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(room, websocket)
