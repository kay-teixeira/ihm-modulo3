"""Handlers 105/1 e 105/2 (Módulo 5)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.domain.models import Payload105_1, Payload105_2
from app.domain.state import StateStore


class Modulo5Handler:
    uris: Sequence[str] = ("105/1", "105/2")

    def handle(
        self,
        uri: str,
        payload: Payload105_1 | Payload105_2,
        *,
        store: StateStore,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        if uri == "105/1":
            assert isinstance(payload, Payload105_1)
            if payload.codigo_evento == 1:
                assert payload.poligono is not None
                return store.apply_regional_abertura(
                    id_alarme=payload.id_alarme,
                    area=payload.area_afetada,
                    causa_raiz=payload.causa_raiz,
                    regra=payload.regra_disparada,
                    qtd=payload.qtd_pacotes_associados,
                    poligono=payload.poligono,
                    ts_src=payload.timestamp,
                    rx_iso=rx_iso,
                    lat_proc_ms=lat_proc_ms,
                    copias=copias,
                )
            return store.apply_regional_restabelecimento(
                id_alarme=payload.id_alarme,
                area=payload.area_afetada,
                causa_raiz=payload.causa_raiz,
                regra=payload.regra_disparada,
                qtd=payload.qtd_pacotes_associados,
                poligono=payload.poligono,
                ts_src=payload.timestamp,
                rx_iso=rx_iso,
                lat_proc_ms=lat_proc_ms,
                copias=copias,
            )

        assert isinstance(payload, Payload105_2)
        return store.apply_oscilacao(
            id_alarme=payload.id_alarme,
            id_consumidor=payload.id_consumidor,
            causa_raiz=payload.causa_raiz,
            regra=payload.regra_disparada,
            frequencia_quedas=payload.frequencia_quedas,
            ts_src=payload.timestamp,
            rx_iso=rx_iso,
            lat_proc_ms=lat_proc_ms,
            copias=copias,
        )
