"""Refuses oversized requests to the GMP routes (413) before their body is in memory.

The body of a request is read before its sign-in is checked, so without this limit anybody could make the service hold
bodies of any size. Real ones are far smaller: a client sends ids only, the System Backend one patient's data."""
from __future__ import annotations

from fastapi import HTTPException
from fastapi.responses import JSONResponse

MAX_BYTES = 5_000_000            # engineering value
_DETAIL = "The request is too large"


class BodyLimit:
    def __init__(self, app, prefix: str = "/gmp/", max_bytes: int = MAX_BYTES):
        self.app, self.prefix, self.max_bytes = app, prefix, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith(self.prefix):
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.max_bytes:
            return await JSONResponse({"detail": _DETAIL}, 413, {"Connection": "close"})(scope, receive, send)
        size = 0

        async def limited():                                 # a chunked body declares no length: count what arrives
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > self.max_bytes:
                raise HTTPException(413, _DETAIL, {"Connection": "close"})
            return message
        await self.app(scope, limited, send)
