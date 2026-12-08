"""Handler genérico — eco de 106/1 e 100/11 (I10)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.domain.state import StateStore


class GenericHandler:
    """106/1 sempre eco; 100/11 eco se reconhecimento≠true, senão confirmação."""

    uris: Sequence[str] = (
        "100/11",
        "106/1",
    )

    def handle(
        self,
        uri: str,
        payload: dict[str, Any],
        *,
        store: StateStore,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        if uri == "100/11":
            raw = payload if isinstance(payload, dict) else {}
            return store.apply_100_11_rx(
                raw,
                rx_iso=rx_iso,
                lat_proc_ms=lat_proc_ms,
                copias=copias,
            )
        del payload, rx_iso, lat_proc_ms, copias
        return store.note_eco(uri)
