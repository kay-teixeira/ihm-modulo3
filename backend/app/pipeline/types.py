"""Tipos compartilhados do pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

Status = Literal["PROCESSADO", "DUPLICADO_DESCARTADO", "INVALIDO", "IGNORADO"]

URI_CATALOG: frozenset[str] = frozenset(
    {
        "99/1",
        "99/2",
        "100/11",
        "102/1",
        "104/1",
        "105/1",
        "105/2",
        "106/1",
        "106/2",
        "106/3",
    }
)

HIGH_FREQ_URIS: frozenset[str] = frozenset({"99/1", "99/2", "104/1"})


@dataclass(slots=True)
class RawDatagram:
    data: bytes
    addr: tuple[str, int]
    t_rx_ns: int
    t_rx_wall_ms: float


@dataclass(slots=True)
class ParseResult:
    ok: bool
    motivo: str | None = None
    uri: str | None = None
    payload: Any = None
    raw_obj: dict[str, Any] | None = None
    canonical_json: str | None = None


@dataclass(slots=True)
class ProcessOutcome:
    status: Status
    motivo: str
    uri: str | None = None
    id_alarme: int | None = None
    codigo_evento: int | None = None
    area_afetada: str | None = None
    alerta_id: str | None = None
    mensagem: str = ""
    copias: int = 1
    seq: int | None = None
    alerta: dict[str, Any] | None = None
    soe: dict[str, Any] | None = None
    changed: bool = False
    ts_src: datetime | None = None
    extras: dict[str, Any] = field(default_factory=dict)
