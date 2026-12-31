"""Tells open pages that something changed. The page then reloads through the normal, checked routes,
so no message text ever travels over the socket."""
import asyncio

from fastapi import WebSocket


class Live:
    def __init__(self) -> None:
        self.sockets: dict[WebSocket, dict] = {}
        self.loop: asyncio.AbstractEventLoop | None = None

    async def add(self, socket: WebSocket, user: dict) -> None:
        await socket.accept()
        self.loop = asyncio.get_running_loop()
        self.sockets[socket] = user

    def remove(self, socket: WebSocket) -> None:
        self.sockets.pop(socket, None)

    def changed(self, space_id: int, member_id: int) -> None:
        """Called from a worker thread. Staff of the space and that one member are told."""
        for socket, user in list(self.sockets.items()):
            if user["space_id"] == space_id and (user["role"] == "staff" or user["id"] == member_id):
                asyncio.run_coroutine_threadsafe(self._send(socket), self.loop)

    async def _send(self, socket: WebSocket) -> None:
        try:
            await socket.send_json({"type": "changed"})
        except Exception:  # a closed page: forget it
            self.remove(socket)
