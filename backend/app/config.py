"""Configuração via ambiente (.env) com padrões da seção 4."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
ZONAS_PATH = BACKEND_ROOT / "config" / "zonas.json"

PoliticaZonas = Literal["log_only", "show_all", "ignore"]
DedupConflict = Literal["discard", "accept"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    udp_host: str = "0.0.0.0"
    udp_port: int = 333
    udp_rcvbuf_bytes: int = 4_194_304
    udp_rx_queue_max: int = 20_000
    udp_allowed_sources: str = ""

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    zona_foco: str = "ZONA_LESTE"
    outras_zonas_politica: PoliticaZonas = "log_only"

    dedup_max_ids: int = 50_000
    dedup_ttl_s: int = 86_400
    dedup_on_conflict: DedupConflict = "discard"

    historico_max: int = 5_000
    api_soe_limit: int = 500
    max_poligono_vertices: int = 1_000

    ws_client_queue_max: int = 256
    ws_heartbeat_s: float = 2.0
    metricas_push_s: float = 1.0
    deadline_alarme_ms: int = 500

    zona_nominal_half_deg: float = 0.02
    mapa_zoom_inicial: int = 14

    log_level: str = "INFO"
    log_dir: str = "./logs"
    log_jsonl_enabled: bool = True

    enable_reset: bool = False
    cors_origins: str = "http://localhost:5173"

    # Integração módulos 1/2/4/6 — seção 3 do complemento.
    med_janela: int = 50
    max_mus: int = 64
    max_reles: int = 32
    mod4_silencio_s: float = 2.0
    atuador_silencio_s: float = 10.0
    telemetria_push_hz: float = 2.0
    atuadores_file: str = "backend/config/atuadores.json"

    # Envio UDP / comandos (Etapa B).
    udp_broadcast_ip: str = "255.255.255.255"
    udp_tx_port: int | None = None  # None → igual a udp_port
    udp_tx_bind_ip: str = ""
    udp_reuse_addr: bool = False  # só para testes multi-módulo na mesma máquina
    enable_commands: bool = True
    cmd_min_interval_ms: int = 200
    cmd_confirm_timeout_s: float = 3.0

    @property
    def effective_udp_tx_port(self) -> int:
        return self.udp_port if self.udp_tx_port is None else self.udp_tx_port

    @field_validator("zona_foco")
    @classmethod
    def _zona_upper(cls, value: str) -> str:
        return value.strip().upper()

    @property
    def allowed_sources(self) -> set[str]:
        if not self.udp_allowed_sources.strip():
            return set()
        return {ip.strip() for ip in self.udp_allowed_sources.split(",") if ip.strip()}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
