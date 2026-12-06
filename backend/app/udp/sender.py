"""Envio UDP broadcast (porta de origem efêmera) — seção 4.3 / I9."""

from __future__ import annotations

import contextlib
import json
import logging
import socket
import threading
from typing import Any

logger = logging.getLogger(__name__)


class UdpSender:
    """Socket de envio thread-safe, separado do receptor."""

    def __init__(
        self,
        *,
        broadcast_ip: str = "255.255.255.255",
        tx_port: int = 333,
        bind_ip: str = "",
        timeout_s: float = 2.0,
    ) -> None:
        self.broadcast_ip = broadcast_ip
        self.tx_port = tx_port
        self.bind_ip = bind_ip.strip()
        self._lock = threading.Lock()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self._sock.settimeout(timeout_s)
        bind_host = self.bind_ip if self.bind_ip else "0.0.0.0"
        self._sock.bind((bind_host, 0))
        self.local_addr = self._sock.getsockname()[:2]
        logger.info(
            "UDP TX pronto bind=%s:%s → %s:%s",
            self.local_addr[0],
            self.local_addr[1],
            self.broadcast_ip,
            self.tx_port,
        )

    def send_json(
        self,
        payload: dict[str, Any],
        host: str | None = None,
        port: int | None = None,
    ) -> int:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
        dest = (host or self.broadcast_ip, int(port if port is not None else self.tx_port))
        with self._lock:
            self._sock.sendto(data, dest)
        return len(data)

    def close(self) -> None:
        with self._lock, contextlib.suppress(OSError):
            self._sock.close()
