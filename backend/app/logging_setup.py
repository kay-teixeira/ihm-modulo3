"""Logging JSON Lines via QueueHandler + QueueListener (seção 11)."""

from __future__ import annotations

import atexit
import logging
import queue
import re
import sys
import time
from logging.handlers import QueueHandler, QueueListener, RotatingFileHandler
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT

# Campos estruturados aceitos no JSONL.
_EXTRA_FIELDS = (
    "evt",
    "uri",
    "id_alarme",
    "codigo_evento",
    "area",
    "status",
    "motivo",
    "src_ip",
    "src_port",
    "bytes",
    "copias",
    "seq",
    "lat_proc_ms",
    "lat_rx_ws_ms",
    "lat_e2e_ms",
    "payload_preview",
    "count",
    "deadline_ms",
)

_CTRL = re.compile(r"[\x00-\x1f\x7f]")

_listener: QueueListener | None = None
_log_queue: queue.SimpleQueue[logging.LogRecord] | None = None
_rate: dict[str, tuple[float, int]] = {}  # uri -> (last_flush_mono, pending_count)


class JsonLineFormatter(logging.Formatter):
    """Uma linha JSON por registro (console + arquivo)."""

    def format(self, record: logging.LogRecord) -> str:
        import json
        from datetime import UTC, datetime

        payload: dict[str, Any] = {
            "ts": datetime.now(tz=UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "evt": getattr(record, "evt", record.getMessage()),
            "logger": record.name,
        }
        msg = record.getMessage()
        if msg and msg != payload["evt"]:
            payload["message"] = msg
        for key in _EXTRA_FIELDS:
            if key == "evt":
                continue
            if hasattr(record, key):
                val = getattr(record, key)
                if val is not None:
                    payload[key] = val
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def payload_preview(data: bytes, limit: int = 120) -> str:
    """Preview ≤120 bytes, repr escapado, sem caracteres de controle."""
    chunk = data[:limit]
    text = chunk.decode("utf-8", errors="replace")
    text = _CTRL.sub(lambda m: f"\\x{ord(m.group(0)):02x}", text)
    return repr(text)


def setup_logging(
    level: str = "INFO",
    *,
    log_dir: str = "./logs",
    jsonl_enabled: bool = True,
) -> None:
    """Configura root logger com fila (sem I/O nas threads RX/processadora)."""
    global _listener, _log_queue

    root = logging.getLogger()
    root.setLevel(level.upper())

    if _listener is not None:
        return

    _log_queue = queue.SimpleQueue()
    queue_handler = QueueHandler(_log_queue)
    # Remove handlers prévios (uvicorn/basicConfig) para evitar I/O direto.
    for h in list(root.handlers):
        root.removeHandler(h)
    root.addHandler(queue_handler)

    formatter = JsonLineFormatter()
    handlers: list[logging.Handler] = []

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    handlers.append(stream)

    if jsonl_enabled:
        path = Path(log_dir)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        path.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            path / "ihm.jsonl",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)

    _listener = QueueListener(_log_queue, *handlers, respect_handler_level=True)
    _listener.start()
    atexit.register(shutdown_logging)


def shutdown_logging() -> None:
    global _listener, _log_queue
    if _listener is not None:
        _listener.stop()
        _listener = None
    _log_queue = None


def log_structured(
    logger: logging.Logger,
    level: int,
    evt: str,
    *,
    message: str | None = None,
    **fields: Any,
) -> None:
    """Emite registro estruturado (apenas enfileira — sem I/O no caller)."""
    extra = {"evt": evt}
    for key, value in fields.items():
        if value is not None:
            extra[key] = value
    logger.log(level, message or evt, extra=extra)


def rate_limited_info(
    logger: logging.Logger,
    uri: str,
    *,
    message: str,
    **fields: Any,
) -> None:
    """No máximo 1 linha INFO/s por URI (alta frequência); detalhe em DEBUG."""
    now = time.monotonic()
    last, pending = _rate.get(uri, (0.0, 0))
    pending += 1
    log_structured(
        logger,
        logging.DEBUG,
        "UDP_RX",
        message=message,
        uri=uri,
        **fields,
    )
    if now - last >= 1.0:
        log_structured(
            logger,
            logging.INFO,
            "UDP_RX_SUMMARY",
            message=f"{uri}: {pending} datagramas no último intervalo",
            uri=uri,
            count=pending,
            status=fields.get("status"),
            motivo=fields.get("motivo"),
        )
        _rate[uri] = (now, 0)
    else:
        _rate[uri] = (last, pending)
