"""Request size limit, security headers and one access-log line per request."""
import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response

log = logging.getLogger("app.access")
MAX_BODY = 11 * 1024 * 1024  # a 10 MB recording plus multipart framing
HEADERS = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
           (b"referrer-policy", b"no-referrer")]


class _TooLarge(Exception):
    pass


class HardeningMiddleware:
    def __init__(self, app: ASGIApp, max_body: int = MAX_BODY):
        self.app, self.max_body = app, max_body

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id, started, status, received = uuid.uuid4().hex[:12], time.monotonic(), 500, 0
        too_large, replied = False, False

        async def limited_receive() -> Message:
            nonlocal received, too_large
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_body:
                too_large = True
                raise _TooLarge
            return message

        async def reject() -> None:
            nonlocal status, replied
            status, replied = 413, True
            await error_response(413, "too_large", "The request is too large.")(scope, receive, send)

        async def secured_send(message: Message) -> None:
            nonlocal status, replied
            if too_large:  # the framework turned the overflow into its own error: replace it with ours
                if not replied:
                    await reject()
                return
            if message["type"] == "http.response.start":
                status, replied = message["status"], True
                headers = list(message.get("headers", [])) + HEADERS + [(b"x-request-id", request_id.encode())]
                if not any(name.lower() == b"cache-control" for name, _ in headers):
                    headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        declared = dict(scope["headers"]).get(b"content-length", b"0")
        try:
            if declared.isdigit() and int(declared) > self.max_body:
                await reject()
            else:
                await self.app(scope, limited_receive, secured_send)
        except _TooLarge:
            if not replied:
                await reject()
        finally:
            log.info("%s %s %s %s %.0fms", request_id, scope["method"], scope["path"], status,
                     (time.monotonic() - started) * 1000)
