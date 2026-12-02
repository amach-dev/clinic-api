import asyncio
import threading

from fastapi import WebSocket


class WebSocketManager:

    def __init__(self):
        self.active_connections: set[WebSocket] = set()
        self.user_connections: dict[int, set[WebSocket]] = {}
        self.connection_loops: dict[WebSocket, asyncio.AbstractEventLoop] = {}
        self._connections_lock = threading.Lock()

    async def connect(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        with self._connections_lock:
            self.active_connections.add(websocket)
            self.user_connections.setdefault(user_id, set()).add(websocket)
            self.connection_loops[websocket] = asyncio.get_running_loop()

    def disconnect(self, websocket: WebSocket):
        with self._connections_lock:
            self.active_connections.discard(websocket)
            self.connection_loops.pop(websocket, None)

            for user_id, connections in tuple(self.user_connections.items()):
                connections.discard(websocket)
                if not connections:
                    del self.user_connections[user_id]

    async def broadcast(self, event: dict):
        with self._connections_lock:
            connections = tuple(self.active_connections)

        for connection in connections:
            try:
                await connection.send_json(event)

            except Exception:
                self.disconnect(connection)

    def publish_to_user(self, user_id: int, event: dict) -> None:
        with self._connections_lock:
            destinations = tuple(
                (connection, self.connection_loops[connection])
                for connection in self.user_connections.get(user_id, ())
            )

        for connection, loop in destinations:
            if loop.is_closed():
                self.disconnect(connection)
                continue

            try:
                loop.call_soon_threadsafe(
                    self._schedule_send,
                    connection,
                    event,
                )
            except RuntimeError:
                self.disconnect(connection)

    def _schedule_send(self, connection: WebSocket, event: dict) -> None:
        asyncio.create_task(self._send(connection, event))

    async def _send(self, connection: WebSocket, event: dict) -> None:
        try:
            await connection.send_json(event)
        except Exception:
            self.disconnect(connection)


websocket_manager = WebSocketManager()