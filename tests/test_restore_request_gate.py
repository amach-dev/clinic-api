import asyncio

from app.core.restore_request_gate import (
    RestoreRequestGate,
    RestoreRequestMiddleware,
)


def make_scope(path="/patients", method="GET"):
    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("localhost", 8000),
    }


async def empty_receive():
    return {"type": "http.request", "body": b"", "more_body": False}


async def collect_message(messages, message):
    messages.append(message)


def test_restore_gate_waits_for_active_requests_and_rejects_new_ones():
    async def scenario():
        gate = RestoreRequestGate()
        assert await gate.enter_request() is True

        restore_task = asyncio.create_task(gate.enter_restore())
        await asyncio.sleep(0)

        assert restore_task.done() is False
        assert await gate.enter_request() is False

        await gate.leave_request()
        assert await restore_task is True
        assert await gate.enter_request() is False

        await gate.leave_restore()
        assert await gate.enter_request() is True
        await gate.leave_request()

    asyncio.run(scenario())


def test_restore_route_does_not_activate_gate_before_authentication():
    async def scenario():
        gate = RestoreRequestGate()
        called = False

        async def downstream(scope, receive, send):
            nonlocal called
            called = True
            await send({"type": "http.response.start", "status": 401, "headers": []})
            await send({"type": "http.response.body", "body": b"unauthorized"})

        middleware = RestoreRequestMiddleware(downstream, gate)
        messages = []
        await middleware(
            make_scope("/backups/restore", "POST"),
            empty_receive,
            lambda message: collect_message(messages, message),
        )

        assert called is True
        assert gate._restoring is False
        assert gate._active_requests == 0
        assert messages[0]["status"] == 401

    asyncio.run(scenario())


def test_middleware_holds_request_slot_until_response_finishes():
    async def scenario():
        gate = RestoreRequestGate()
        response_started = asyncio.Event()
        finish_response = asyncio.Event()

        async def downstream(scope, receive, send):
            response_started.set()
            await finish_response.wait()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"ok"})

        middleware = RestoreRequestMiddleware(downstream, gate)
        messages = []
        request_task = asyncio.create_task(
            middleware(
                make_scope(),
                empty_receive,
                lambda message: collect_message(messages, message),
            )
        )
        await response_started.wait()

        restore_task = asyncio.create_task(gate.enter_restore())
        await asyncio.sleep(0)
        assert restore_task.done() is False

        finish_response.set()
        await request_task
        assert await restore_task is True
        await gate.leave_restore()

    asyncio.run(scenario())
