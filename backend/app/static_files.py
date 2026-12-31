"""Static files that browsers re-check on every load.

Without a Cache-Control header a browser may reuse an old copy without asking the server
(heuristic caching). Seen on the practice line: the browser kept running an old script after
it had been fixed. "no-cache" means the browser must check first; an unchanged file still
comes back as a cheap 304.
"""
from __future__ import annotations

import mimetypes

from fastapi.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

# Twilio's <Play> accepts audio/wav, audio/wave and audio/x-wav. Fix the type rather than trust each Python version's table.
mimetypes.add_type("audio/x-wav", ".wav")


class FreshStaticFiles(StaticFiles):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_header(message):
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"cache-control"]
                headers.append((b"cache-control", b"no-cache"))
                message = {**message, "headers": headers}
            await send(message)

        await super().__call__(scope, receive, send_with_header)
