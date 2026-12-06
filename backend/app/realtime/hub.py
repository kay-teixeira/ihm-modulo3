"""Hub WebSocket: filas por cliente; publish thread-safe (seção 6.3)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from starlette.websockets import WebSocket

from app.config import Settings
from app.logging_setup import log_structured
from app.realtime.metrics import MetricsRegistry

logger = logging.getLogger("ihm.hub")


@dataclass
class ClientConnection:
    websocket: WebSocket
    queue: asyncio.Queue[dict[str, Any]]
    sender_task: asyncio.Task[None] | None = None
    closed: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


class Hub:
    def __init__(self, settings: Settings, metrics: MetricsRegistry) -> None:
        self.settings = settings
        self.metrics = metrics
        self._clients: dict[int, ClientConnection] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self.ws_desconexoes_por_fila_cheia = 0

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @property
    def client_count(self) -> int:
        return sum(1 for c in self._clients.values() if not c.closed)

    def register_client_unlocked(
        self,
        websocket: WebSocket,
        client_queue: asyncio.Queue[dict[str, Any]],
    ) -> ClientConnection:
        """Registrar cliente — chamar sob StateStore.lock junto com o snapshot."""
        client = ClientConnection(websocket=websocket, queue=client_queue)
        self._clients[id(client)] = client
        return client

    def unregister_client(self, client: ClientConnection) -> None:
        self._clients.pop(id(client), None)
        client.closed = True

    def attach_sender(self, client: ClientConnection) -> None:
        client.sender_task = asyncio.create_task(
            self._sender_loop(client),
            name=f"ws-sender-{id(client)}",
        )

    async def _sender_loop(self, client: ClientConnection) -> None:
        try:
            while not client.closed:
                msg = await client.queue.get()
                payload = dict(msg)
                t_rx_ns = payload.pop("_t_rx_ns", None)
                await client.websocket.send_json(payload)
                if t_rx_ns is not None:
                    lat_rx_ws_ms = (time.perf_counter_ns() - int(t_rx_ns)) / 1_000_000.0
                    self.metrics.lat_rx_ws_ms.add(lat_rx_ws_ms)
                    if lat_rx_ws_ms > self.settings.deadline_alarme_ms:
                        self.metrics.violacoes_deadline += 1
                        log_structured(
                            logger,
                            logging.WARNING,
                            "DEADLINE_VIOLADO",
                            message=(
                                f"lat_rx_ws_ms={lat_rx_ws_ms:.3f} > "
                                f"deadline={self.settings.deadline_alarme_ms}"
                            ),
                            lat_rx_ws_ms=round(lat_rx_ws_ms, 3),
                            deadline_ms=self.settings.deadline_alarme_ms,
                            seq=payload.get("seq"),
                        )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.debug("sender encerrado id=%s", id(client), exc_info=True)
        finally:
            self.unregister_client(client)

    def publish_threadsafe(self, message: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or not loop.is_running():
            return
        try:
            loop.call_soon_threadsafe(self._publish, message)
        except RuntimeError:
            return

    def _publish(self, message: dict[str, Any]) -> None:
        for client in list(self._clients.values()):
            if client.closed:
                continue
            try:
                client.queue.put_nowait(dict(message))
            except asyncio.QueueFull:
                self.ws_desconexoes_por_fila_cheia += 1
                asyncio.create_task(self._close_slow_client(client))

    async def _close_slow_client(self, client: ClientConnection) -> None:
        if client.closed:
            return
        client.closed = True
        with contextlib.suppress(Exception):
            await client.websocket.close(code=1013)
        if client.sender_task and not client.sender_task.done():
            client.sender_task.cancel()
        self.unregister_client(client)

    async def close_all(self, code: int = 1001) -> None:
        for client in list(self._clients.values()):
            client.closed = True
            with contextlib.suppress(Exception):
                await client.websocket.close(code=code)
            if client.sender_task and not client.sender_task.done():
                client.sender_task.cancel()
            self.unregister_client(client)
