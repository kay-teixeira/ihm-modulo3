"""Handler 104/1 (Módulo 4 — filtragem)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.domain.models import Payload104_1
from app.domain.state import StateStore


class Modulo4Handler:
    uris: Sequence[str] = ("104/1",)

    def handle(
        self,
        uri: str,
        payload: Payload104_1,
        *,
        store: StateStore,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        del uri, lat_proc_ms, copias
        assert isinstance(payload, Payload104_1)
        return store.apply_filtragem_mod4(
            eventos_total=payload.eventos_total,
            eventos_por_mu=[
                {"idMU": e.idMU, "qtd": e.qtd} for e in payload.eventos_por_mu
            ],
            timestamp=payload.timestamp,
            rx_iso=rx_iso,
        )
