"""Handler 102/1 (Módulo 2 — proteção)."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.domain.models import Payload102_1
from app.domain.state import StateStore

logger = logging.getLogger(__name__)

_TIPOS_CONHECIDOS = frozenset({"ANSI_50", "ANSI_51"})
_STATUS_CONHECIDOS = frozenset({"INICIO", "FIM"})


class Modulo2Handler:
    uris: Sequence[str] = ("102/1",)

    def handle(
        self,
        uri: str,
        payload: Payload102_1,
        *,
        store: StateStore,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        del uri
        assert isinstance(payload, Payload102_1)
        if payload.tipo_falha not in _TIPOS_CONHECIDOS:
            logger.warning("tipo_falha estendido: %s", payload.tipo_falha)
        if payload.status_evento not in _STATUS_CONHECIDOS:
            logger.warning("status_evento estendido: %s", payload.status_evento)
        return store.apply_protecao(
            idMU=payload.idMU,
            tipo_falha=payload.tipo_falha,
            status_evento=payload.status_evento,
            ts_src=payload.timestamp,
            rx_iso=rx_iso,
            lat_proc_ms=lat_proc_ms,
            copias=copias,
        )
