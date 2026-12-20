"""The built Mini App, served from the same address as the API."""

from pathlib import Path

from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send
from starlette.websockets import WebSocketClose

MINI_APP = Path(__file__).resolve().parents[3] / "frontend" / "dist"


class MiniApp(StaticFiles):
    def __init__(self, directory: Path) -> None:
        super().__init__(directory=directory, html=True)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket":  # an address the API does not know
            await WebSocketClose()(scope, receive, send)
        else:
            await super().__call__(scope, receive, send)

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        # The names of built files change with their content. Without the rule for the page itself,
        # Telegram keeps showing an old version that asks for files that no longer exist.
        is_built = Path(path).parts[0:1] == ("assets",) and response.status_code < 400
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if is_built else "no-cache"
        )
        return response
