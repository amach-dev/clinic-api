from typing import Annotated

from fastapi import APIRouter, Depends,WebSocket, WebSocketDisconnect
import os


from app.core.websocket_manager import websocket_manager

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
    # Validate browser origin
    origin = websocket.headers.get("origin")

    allowed_origins = {
        item.strip()
        for item in os.getenv("CORS_ORIGINS", "").split(",")
        if item.strip()
    }

    if origin and origin not in allowed_origins:
        await websocket.close(code=1008)
        return

    # Validate WebSocket ticket
    payload = decode_websocket_ticket(ticket or "")

    if payload is None:
        await websocket.close(code=1008)
        return

    # Extract user ID
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        await websocket.close(code=1008)
        return

    # Verify that the user still exists and is active
    db = SessionLocal()

    try:
        user_repository = UserRepository(db)
        user = user_repository.get_by_id(user_id)

        if user is None or not user.is_active:
            await websocket.close(code=1008)
            return

    finally:
        db.close()

    # Prevent ticket reuse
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