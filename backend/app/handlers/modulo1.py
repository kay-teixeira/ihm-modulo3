"""Handlers 99/1 e 99/2 (Módulo 1 — medição)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.domain.models import Payload99
from app.domain.state import StateStore


class Modulo1Handler:
    uris: Sequence[str] = ("99/1", "99/2")

    def handle(
        self,
        uri: str,
        payload: Payload99,
        *,
        store: StateStore,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        assert isinstance(payload, Payload99)
        return store.apply_medicao(
            uri=uri,
            id_mu=payload.idMU,
            id_ativo=payload.idAtivo,
            ts_src=payload.ts_src,
            medidas=payload.medidas,
            variavel_descrepante=payload.variavelDescrepante,
            fase_descrepante=payload.faseDescrepante,
            rx_iso=rx_iso,
            lat_proc_ms=lat_proc_ms,
            copias=copias,
        )
