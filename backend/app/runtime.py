"""Contexto de execução compartilhado (UDP + processadora + hub)."""

from __future__ import annotations

import logging
import queue
import socket
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app import __version__
from app.config import Settings, get_settings
from app.domain.state import StateStore
from app.logging_setup import log_structured, payload_preview, rate_limited_info
from app.pipeline.dedup import DedupStore
from app.pipeline.processor import PipelineProcessor
from app.pipeline.types import HIGH_FREQ_URIS, ProcessOutcome, RawDatagram
from app.realtime.hub import Hub
from app.realtime.metrics import MetricsRegistry
from app.udp.receiver import UdpReceiver
from app.udp.sender import UdpSender

logger = logging.getLogger("ihm.pipeline")


def local_ipv4_addresses() -> list[str]:
    addrs: set[str] = set()
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                addrs.add(str(info[4][0]))
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            addrs.add(s.getsockname()[0])
    except OSError:
        pass
    addrs.add("127.0.0.1")
    return sorted(addrs)


@dataclass
class AppRuntime:
    settings: Settings
    store: StateStore
    dedup: DedupStore
    processor: PipelineProcessor
    metrics: MetricsRegistry
    hub: Hub
    rx_q: queue.Queue[RawDatagram]
    receiver: UdpReceiver | None = None
    sender: UdpSender | None = None
    _processor_thread: threading.Thread | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    started_mono: float = field(default_factory=time.monotonic)
    udp_bind_error: str | None = None

    @classmethod
    def create(cls, settings: Settings | None = None) -> AppRuntime:
        cfg = settings or get_settings()
        store = StateStore(cfg)
        dedup = DedupStore(cfg)
        processor = PipelineProcessor(store=store, settings=cfg, dedup=dedup)
        metrics = MetricsRegistry()
        hub = Hub(cfg, metrics)
        rx_q: queue.Queue[RawDatagram] = queue.Queue(maxsize=cfg.udp_rx_queue_max)
        sender = UdpSender(
            broadcast_ip=cfg.udp_broadcast_ip,
            tx_port=cfg.effective_udp_tx_port,
            bind_ip=cfg.udp_tx_bind_ip,
        )
        return cls(
            settings=cfg,
            store=store,
            dedup=dedup,
            processor=processor,
            metrics=metrics,
            hub=hub,
            rx_q=rx_q,
            sender=sender,
        )

    def start_threads(self) -> None:
        self._stop.clear()
        self.started_mono = time.monotonic()
        self.receiver = UdpReceiver(
            self.settings.udp_host,
            self.settings.udp_port,
            self.rx_q,
            rcvbuf_bytes=self.settings.udp_rcvbuf_bytes,
        )
        try:
            self.receiver.start()
            self.udp_bind_error = None
        except RuntimeError as exc:
            self.udp_bind_error = str(exc)
            logger.exception("%s", self.udp_bind_error)
            # Mantém API no ar com udp_bound=false (T19).

        self._processor_thread = threading.Thread(
            target=self._processor_loop,
            name="processor",
            daemon=True,
        )
        self._processor_thread.start()

    def stop_threads(self) -> None:
        self._stop.set()
        if self.receiver is not None:
            self.receiver.stop()
        if self._processor_thread is not None:
            self._processor_thread.join(timeout=2.0)
            self._processor_thread = None
        if self.sender is not None:
            self.sender.close()
            self.sender = None

    def _processor_loop(self) -> None:
        while not self._stop.is_set():
            try:
                raw = self.rx_q.get(timeout=0.2)
            except queue.Empty:
                self._sync_queue_metrics()
                continue
            outcome = self.processor.process_raw(raw)
            self._after_process(outcome, raw)
            self._sync_queue_metrics()

    def _sync_queue_metrics(self) -> None:
        depth = self.rx_q.qsize()
        drops = self.receiver.fila_descartes if self.receiver else 0
        with self.store.lock:
            self.store._refresh_pacotes_por_s_unlocked()
            bag = self.store.metricas["fila_rx_profundidade"]
            bag["atual"] = depth
            bag["max"] = max(int(bag.get("max", 0)), depth)
            self.store.metricas["fila_descartes"] = drops
            self.store.metricas["clientes_ws"] = self.hub.client_count
            self.store.metricas["ws_desconexoes_por_fila_cheia"] = (
                self.hub.ws_desconexoes_por_fila_cheia
            )
            lag = self.metrics.loop_lag_summary()
            self.store.metricas["loop_lag_ms"] = lag
            self.store.metricas["violacoes_deadline"] = self.metrics.violacoes_deadline

    def _after_process(self, outcome: ProcessOutcome, raw: RawDatagram) -> None:
        # Fora do lock: métricas de latência, log enfileirado e publish no hub.
        lat_proc = None
        if outcome.soe and "lat_proc_ms" in outcome.soe:
            lat_proc = float(outcome.soe["lat_proc_ms"])
            self.metrics.lat_proc_ms.add(lat_proc)

        self._log_outcome(outcome, raw, lat_proc)

        if not outcome.changed or outcome.seq is None:
            return

        msg: dict[str, Any] = {
            "type": "evento",
            "seq": outcome.seq,
            "server_ts_ms": time.time() * 1000.0,
            "t_rx_server_ms": raw.t_rx_wall_ms,
            "lat_proc_ms": lat_proc if lat_proc is not None else 0.0,
            "acao": outcome.motivo,
            "alerta": outcome.alerta,
            "soe": outcome.soe,
            "_t_rx_ns": raw.t_rx_ns,
        }
        self.hub.publish_threadsafe(msg)

    def _log_outcome(
        self,
        outcome: ProcessOutcome,
        raw: RawDatagram,
        lat_proc: float | None,
    ) -> None:
        """Enfileira log (QueueHandler) — sem I/O nesta thread."""
        uri = outcome.uri
        fields: dict[str, Any] = {
            "uri": uri,
            "id_alarme": outcome.id_alarme,
            "codigo_evento": outcome.codigo_evento,
            "area": outcome.area_afetada,
            "status": outcome.status,
            "motivo": outcome.motivo,
            "src_ip": raw.addr[0],
            "src_port": raw.addr[1],
            "bytes": len(raw.data),
            "copias": outcome.copias,
            "seq": outcome.seq,
            "lat_proc_ms": lat_proc,
            "payload_preview": payload_preview(raw.data),
        }
        if uri in {"105/1", "105/2"}:
            log_structured(
                logger,
                logging.INFO,
                "UDP_105",
                message=f"{uri} {outcome.status} {outcome.motivo}",
                **fields,
            )
            return
        if uri in HIGH_FREQ_URIS:
            fields_hf = {k: v for k, v in fields.items() if k != "uri"}
            rate_limited_info(
                logger,
                uri or "?",
                message=f"{uri} {outcome.status}",
                **fields_hf,
            )
            return
        # Demais URIs: DEBUG (evita inundar); INVALIDO/IGNORADO em INFO.
        level = (
            logging.INFO
            if outcome.status in {"INVALIDO", "IGNORADO"}
            else logging.DEBUG
        )
        log_structured(
            logger,
            level,
            "UDP_RX",
            message=f"{uri} {outcome.status} {outcome.motivo}",
            **fields,
        )

    def reset_all(self) -> int:
        self.dedup.reset()
        self.metrics.reset()
        if self.receiver is not None:
            self.receiver.fila_descartes = 0
        seq = self.store.reset()
        self.hub.publish_threadsafe(
            {
                "type": "evento",
                "seq": seq,
                "server_ts_ms": time.time() * 1000.0,
                "t_rx_server_ms": None,
                "lat_proc_ms": None,
                "acao": "RESET",
                "alerta": None,
                "soe": None,
            }
        )
        return seq

    def metrics_payload(self) -> dict[str, Any]:
        with self.store.lock:
            self.store._refresh_pacotes_por_s_unlocked()
            for info in self.store.outros_modulos.values():
                now = time.monotonic()
                cutoff = now - 1.0
                while info._window and info._window[0] < cutoff:
                    info._window.popleft()
                info.taxa_pps = float(len(info._window))
            base = dict(self.store.metricas)
        base.update(self.metrics.as_dict())
        stats = self.dedup.snapshot_copy_stats()
        base["eventos_com_1_2_3_copias"] = {
            "1": stats["eventos_com_1_copia"],
            "2": stats["eventos_com_2_copias"],
            "3": stats["eventos_com_3_copias"],
        }
        base["clientes_ws"] = self.hub.client_count
        base["ws_desconexoes_por_fila_cheia"] = self.hub.ws_desconexoes_por_fila_cheia
        return base

    def health(self) -> dict[str, Any]:
        udp_bound = bool(self.receiver and self.receiver.udp_bound)
        return {
            "status": "ok" if udp_bound else "degraded",
            "udp_bound": udp_bound,
            "udp_host": (
                self.receiver.bound_host
                if self.receiver and self.receiver.bound_host
                else self.settings.udp_host
            ),
            "udp_port": (
                self.receiver.bound_port
                if self.receiver and self.receiver.bound_port is not None
                else self.settings.udp_port
            ),
            "enderecos_locais_ipv4": local_ipv4_addresses(),
            "clientes_ws": self.hub.client_count,
            "uptime_s": time.monotonic() - self.started_mono,
            "seq": self.store.seq,
            "versao": __version__,
            "udp_bind_error": self.udp_bind_error,
            "udp_tx": {
                "broadcast_ip": self.settings.udp_broadcast_ip,
                "tx_port": self.settings.effective_udp_tx_port,
                "bind_ip": self.settings.udp_tx_bind_ip or None,
            },
        }
