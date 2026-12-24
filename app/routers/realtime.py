from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
import os

from app.core.websocket_manager import websocket_manager
from app.core.restore_request_gate import restore_request_gate

from app.db.database import SessionLocal
from app.repositories.user_repository import UserRepository
from app.dependencies import get_current_user
from app.core.security import (
    create_websocket_ticket,
    WEBSOCKET_TICKET_EXPIRE_SECONDS,
    decode_websocket_ticket,
    consume_websocket_ticket,
)
from app.schemas.realtime import WebSocketTicketResponse
from app.models import User


router = APIRouter(
    prefix="/realtime",
    tags=["Realtime"],
)


@router.post(
    "/ticket",
    response_model=WebSocketTicketResponse,
)
def issue_websocket_ticket(
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    ticket = create_websocket_ticket(current_user.id)
    return {
        "ticket": ticket,
        "expires_in": WEBSOCKET_TICKET_EXPIRE_SECONDS,
    }


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    ticket: str | None = None,
):
    origin = websocket.headers.get("origin")
    allowed_origins = {
        item.strip()
        for item in os.getenv("CORS_ORIGINS", "").split(",")
        if item.strip()
    }
    if origin and origin not in allowed_origins:
        await websocket.close(code=1008)
        return

    payload = decode_websocket_ticket(ticket or "")
    if payload is None:
        await websocket.close(code=1008)
        return

    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        await websocket.close(code=1008)
        return

    # Register the initial DB check with the restore gate. Existing sockets do not
    # query the database after connecting, but new handshakes wait until restore ends.
    entered = await restore_request_gate.enter_request()
    if not entered:
        await websocket.close(
            code=1013,
            reason="Database restore is in progress. Retry shortly.",
        )
        return

    try:
        db = SessionLocal()
        try:
            user_repository = UserRepository(db)
            user = user_repository.get_by_id(user_id)
            if user is None or not user.is_active:
                await websocket.close(code=1008)
                return
        finally:
            db.close()
    finally:
        await restore_request_gate.leave_request()

    if not consume_websocket_ticket(payload):
        await websocket.close(code=1008)
        return

    await websocket_manager.connect(websocket, user_id)
    try:
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)
    except Exception:
        websocket_manager.disconnect(websocket)
