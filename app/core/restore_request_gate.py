"""Temporarily stop new HTTP requests while a database restore is running."""

import asyncio

from starlette.responses import JSONResponse


class RestoreRequestGate:
    def __init__(self) -> None:
        self._condition = asyncio.Condition()
        self._active_requests = 0
        self._restoring = False

    async def enter_request(self) -> bool:
        async with self._condition:
            if self._restoring:
                return False
            self._active_requests += 1
            return True

    async def leave_request(self) -> None:
        async with self._condition:
            self._active_requests -= 1
            self._condition.notify_all()

    async def enter_restore(self) -> bool:
        async with self._condition:
            if self._restoring:
                return False
            self._restoring = True
            try:
                await self._condition.wait_for(lambda: self._active_requests == 0)
            except BaseException:
                self._restoring = False
                self._condition.notify_all()
                raise
            return True

    async def leave_restore(self) -> None:
        async with self._condition:
            self._restoring = False
            self._condition.notify_all()


class RestoreRequestMiddleware:
    """Count full ASGI request lifetimes, including streamed responses."""

    def __init__(self, app, gate: RestoreRequestGate):
        self.app = app
        self.gate = gate

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        is_restore_request = (
            scope.get("method") == "POST"
            and scope.get("path", "").rstrip("/") == "/backups/restore"
        )
        if is_restore_request:
            # The endpoint enters maintenance mode only after authentication and
            # permission checks. Probes without permission cannot pause the API.
            await self.app(scope, receive, send)
            return

        entered = await self.gate.enter_request()
        if not entered:
            response = JSONResponse(
                status_code=503,
                content={"detail": "Database restore is in progress. Retry the request shortly."},
                headers={"Retry-After": "5"},
            )
            await response(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        finally:
            await self.gate.leave_request()


restore_request_gate = RestoreRequestGate()
