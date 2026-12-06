"""Handlers 106/2 e 106/3 (Módulo 6 — atuadores)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.domain.models import Payload106_2, Payload106_3
from app.domain.state import StateStore


class Modulo6Handler:
    uris: Sequence[str] = ("106/2", "106/3")

    def handle(
        self,
        uri: str,
        payload: Payload106_2 | Payload106_3,
        *,
        store: StateStore,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        if uri == "106/2":
            assert isinstance(payload, Payload106_2)
            return store.apply_atuador_estado(
                id_rele=payload.id_rele,
                estado_atual=payload.estado_atual,
                rx_iso=rx_iso,
                lat_proc_ms=lat_proc_ms,
                copias=copias,
            )
        assert isinstance(payload, Payload106_3)
        return store.apply_atuador_falha(
            id_rele=payload.id_rele,
            estado_comandado=payload.estado_comandado,
            estado_atual=payload.estado_atual,
            rx_iso=rx_iso,
            lat_proc_ms=lat_proc_ms,
            copias=copias,
        )
