"""Processadora: parser → dedup → handler → StateStore (única escritora)."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime
from typing import Any

from app.config import Settings, get_settings
from app.domain.state import StateStore
from app.handlers.registry import HandlerRegistry, build_default_registry
from app.pipeline.dedup import DedupStore
from app.pipeline.parser import parse_datagram
from app.pipeline.types import ProcessOutcome, RawDatagram

logger = logging.getLogger(__name__)


class PipelineProcessor:
    def __init__(
        self,
        store: StateStore | None = None,
        settings: Settings | None = None,
        registry: HandlerRegistry | None = None,
        dedup: DedupStore | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.store = store or StateStore(self.settings)
        self.registry = registry or build_default_registry()
        self.dedup = dedup or DedupStore(self.settings)

    def reset(self) -> int:
        self.dedup.reset()
        return self.store.reset()

    def process_bytes(
        self,
        data: bytes,
        *,
        addr: tuple[str, int] = ("127.0.0.1", 0),
        t_rx_ns: int | None = None,
        t_rx_wall_ms: float | None = None,
    ) -> ProcessOutcome:
        raw = RawDatagram(
            data=data,
            addr=addr,
            t_rx_ns=t_rx_ns if t_rx_ns is not None else time.perf_counter_ns(),
            t_rx_wall_ms=(
                t_rx_wall_ms if t_rx_wall_ms is not None else time.time() * 1000.0
            ),
        )
        return self.process_raw(raw)

    def process_raw(self, raw: RawDatagram) -> ProcessOutcome:
        self.store.record_rx(len(raw.data))
        src_ip = raw.addr[0]
        parsed = parse_datagram(raw.data, src_ip=src_ip, settings=self.settings)
        rx_iso = datetime.fromtimestamp(raw.t_rx_wall_ms / 1000.0, tz=UTC)
        t0 = time.perf_counter_ns()

        if not parsed.ok:
            motivo = parsed.motivo or "ERRO_INTERNO"
            with self.store.lock:
                hold0 = time.perf_counter_ns()
                self.store.metricas["invalidos"] += 1
                self.store._inc_motivo("invalidos_por_motivo", motivo)
                if parsed.uri:
                    por_uri: dict[str, int] = self.store.metricas["por_uri"]
                    por_uri[parsed.uri] = por_uri.get(parsed.uri, 0) + 1
                self.store.add_diagnostico(
                    {
                        "status": "INVALIDO",
                        "motivo": motivo,
                        "uri": parsed.uri,
                        "src_ip": src_ip,
                        "src_port": raw.addr[1],
                        "rx_iso": rx_iso.isoformat().replace("+00:00", "Z"),
                    }
                )
                self.store.note_lock_hold((time.perf_counter_ns() - hold0) / 1000.0)
            return ProcessOutcome(
                status="INVALIDO",
                motivo=motivo,
                uri=parsed.uri,
            )

        assert parsed.uri is not None
        uri = parsed.uri
        with self.store.lock:
            por_uri = self.store.metricas["por_uri"]
            por_uri[uri] = por_uri.get(uri, 0) + 1

        # Dedup apenas 105/1 e 105/2.
        copias = 1
        if uri in {"105/1", "105/2"}:
            id_alarme = int(parsed.payload.id_alarme)
            assert parsed.canonical_json is not None
            with self.store.lock:
                hold0 = time.perf_counter_ns()
                dres = self.dedup.check_and_register(id_alarme, parsed.canonical_json)
                stats = self.dedup.snapshot_copy_stats()
                self.store.metricas["eventos_com_1_2_3_copias"] = {
                    "1": stats["eventos_com_1_copia"],
                    "2": stats["eventos_com_2_copias"],
                    "3": stats["eventos_com_3_copias"],
                }
                if dres.status in {"DUPLICATE", "CONFLICT"}:
                    if (
                        dres.status == "CONFLICT"
                        and self.settings.dedup_on_conflict == "discard"
                    ):
                        self.store.metricas["duplicados_descartados"] += 1
                        self.store.add_diagnostico(
                            {
                                "status": "DUPLICADO_DESCARTADO",
                                "motivo": "ID_CONFLITO",
                                "uri": uri,
                                "id_alarme": id_alarme,
                            }
                        )
                        self.store.note_lock_hold(
                            (time.perf_counter_ns() - hold0) / 1000.0
                        )
                        return ProcessOutcome(
                            status="DUPLICADO_DESCARTADO",
                            motivo="ID_CONFLITO",
                            uri=uri,
                            id_alarme=id_alarme,
                            copias=dres.copias,
                        )
                    if dres.status == "DUPLICATE":
                        self.store.metricas["duplicados_descartados"] += 1
                        self.store.note_lock_hold(
                            (time.perf_counter_ns() - hold0) / 1000.0
                        )
                        return ProcessOutcome(
                            status="DUPLICADO_DESCARTADO",
                            motivo="DUPLICADO_DESCARTADO",
                            uri=uri,
                            id_alarme=id_alarme,
                            copias=dres.copias,
                        )
                self.store.note_lock_hold((time.perf_counter_ns() - hold0) / 1000.0)
                copias = dres.copias

        handler = self.registry.get(uri)
        if handler is None:
            with self.store.lock:
                self.store.metricas["invalidos"] += 1
                self.store._inc_motivo("invalidos_por_motivo", "URI_DESCONHECIDA")
            return ProcessOutcome(
                status="INVALIDO",
                motivo="URI_DESCONHECIDA",
                uri=uri,
            )

        lat_proc_ms = (time.perf_counter_ns() - raw.t_rx_ns) / 1_000_000.0
        try:
            with self.store.lock:
                hold0 = time.perf_counter_ns()
                result = handler.handle(
                    uri,
                    parsed.payload,
                    store=self.store,
                    rx_iso=rx_iso,
                    lat_proc_ms=lat_proc_ms,
                    copias=copias,
                )
                self.store.note_lock_hold((time.perf_counter_ns() - hold0) / 1000.0)
        except Exception:
            logger.exception("ERRO_INTERNO no handler uri=%s", uri)
            with self.store.lock:
                self.store.metricas["invalidos"] += 1
                self.store._inc_motivo("invalidos_por_motivo", "ERRO_INTERNO")
                self.store.add_diagnostico(
                    {
                        "status": "INVALIDO",
                        "motivo": "ERRO_INTERNO",
                        "uri": uri,
                    }
                )
            return ProcessOutcome(status="INVALIDO", motivo="ERRO_INTERNO", uri=uri)

        # Ajusta lat_proc com tempo total até publish-ready.
        lat_proc_ms = (time.perf_counter_ns() - t0) / 1_000_000.0 + (
            (t0 - raw.t_rx_ns) / 1_000_000.0
        )
        if result.get("soe"):
            result["soe"]["lat_proc_ms"] = lat_proc_ms

        id_raw = getattr(parsed.payload, "id_alarme", None)
        codigo = getattr(parsed.payload, "codigo_evento", None)
        area = getattr(parsed.payload, "area_afetada", None)
        outcome_id = id_raw if isinstance(id_raw, int) else None

        return ProcessOutcome(
            status=result["status"],
            motivo=result["motivo"],
            uri=uri,
            id_alarme=outcome_id,
            codigo_evento=codigo if isinstance(codigo, int) else None,
            area_afetada=area if isinstance(area, str) else None,
            alerta_id=result.get("alerta_id"),
            mensagem=(result.get("soe") or {}).get("mensagem", ""),
            copias=copias,
            seq=result.get("seq"),
            alerta=result.get("alerta"),
            soe=result.get("soe"),
            changed=bool(result.get("changed")),
            ts_src=getattr(parsed.payload, "timestamp", None),
        )

    def process_json_obj(self, obj: dict[str, Any], **kwargs: Any) -> ProcessOutcome:
        import json

        return self.process_bytes(
            json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            **kwargs,
        )
