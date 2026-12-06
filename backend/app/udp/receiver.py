"""Thread udp-rx: apenas recvfrom + put_nowait (seção 6.1)."""

from __future__ import annotations

import contextlib
import errno
import logging
import queue
import socket
import threading
import time
from collections.abc import Callable

from app.pipeline.types import RawDatagram

logger = logging.getLogger(__name__)

# Windows: WSAECONNRESET
_WSAECONNRESET = getattr(errno, "WSAECONNRESET", 10054)


class UdpReceiver:
    """Socket UDP bloqueante em thread dedicada. Sem parse/lock/log de arquivo no laço."""

    def __init__(
        self,
        host: str,
        port: int,
        rx_q: queue.Queue[RawDatagram],
        *,
        rcvbuf_bytes: int = 4_194_304,
        on_drop: Callable[[], None] | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.rx_q = rx_q
        self.rcvbuf_bytes = rcvbuf_bytes
        self.on_drop = on_drop
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._sock: socket.socket | None = None
        self.bound_port: int | None = None
        self.bound_host: str | None = None
        self.udp_bound = False
        self.effective_rcvbuf: int | None = None
        self.bind_error: str | None = None
        self.fila_descartes = 0
        self._last_drop_warn_mono = 0.0
        self._oserror_streak = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Proibido SO_REUSEADDR (Windows poderia "roubar" a porta).
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self.rcvbuf_bytes)
        sock.settimeout(0.5)
        try:
            sock.bind((self.host, self.port))
        except OSError as exc:
            self.bind_error = f"Falha ao bind UDP em {self.host}:{self.port}: {exc}"
            sock.close()
            self.udp_bound = False
            raise RuntimeError(self.bind_error) from exc

        self._sock = sock
        self.bound_host, self.bound_port = sock.getsockname()[:2]
        self.effective_rcvbuf = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
        self.udp_bound = True
        # Log de bind/rcvbuf fora do laço de recepção.
        logger.info(
            "UDP bound host=%s port=%s rcvbuf_efetivo=%s",
            self.bound_host,
            self.bound_port,
            self.effective_rcvbuf,
        )
        self._thread = threading.Thread(
            target=self._run,
            name="udp-rx",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        self._thread = None
        if self._sock is not None:
            with contextlib.suppress(OSError):
                self._sock.close()
            self._sock = None
        self.udp_bound = False

    def _run(self) -> None:
        sock = self._sock
        assert sock is not None
        while not self._stop.is_set():
            try:
                data, addr = sock.recvfrom(65535)
            except TimeoutError:
                continue
            except OSError as exc:
                if self._stop.is_set():
                    break
                winerror = getattr(exc, "winerror", None)
                err = getattr(exc, "errno", None)
                # WSAECONNRESET / conexão resetada: continuar.
                if err in {errno.ECONNRESET, _WSAECONNRESET} or winerror == _WSAECONNRESET:
                    self._oserror_streak += 1
                    if self._oserror_streak > 1:
                        time.sleep(0.01)
                    continue
                self._oserror_streak += 1
                if self._oserror_streak > 1:
                    time.sleep(0.01)
                continue
            else:
                self._oserror_streak = 0

            # Primeira instrução após o retorno do recvfrom:
            t_rx_ns = time.perf_counter_ns()
            t_rx_wall_ms = time.time() * 1000.0
            try:
                self.rx_q.put_nowait(
                    RawDatagram(
                        data=data,
                        addr=(addr[0], int(addr[1])),
                        t_rx_ns=t_rx_ns,
                        t_rx_wall_ms=t_rx_wall_ms,
                    )
                )
            except queue.Full:
                self.fila_descartes += 1
                if self.on_drop is not None:
                    self.on_drop()
                # Sem log síncrono de arquivo; aviso rate-limited via logger (console).
                now = time.monotonic()
                if now - self._last_drop_warn_mono >= 1.0:
                    self._last_drop_warn_mono = now
                    logger.warning("UDP RX fila cheia; datagrama descartado")
