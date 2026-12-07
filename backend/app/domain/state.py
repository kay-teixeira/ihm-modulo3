"""StateStore — única escritora (thread processadora); lock só em memória."""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from collections import deque
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from app.config import PROJECT_ROOT, Settings, get_settings
from app.domain.models import Payload100_11
from app.domain.zones import centro_mapa_foco, zona_por_consumidor

AlertaEstado = Literal["ATIVO", "NORMALIZADO"]

logger = logging.getLogger("ihm.state")

_COMANDO_ALVO = {"ABRIR": "ABERTO", "FECHAR": "FECHADO"}


def _utc_iso(dt: datetime | None = None) -> str:
    value = dt or datetime.now(UTC)
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def centroide_poligono(poligono: list[list[float]]) -> list[float]:
    if not poligono:
        raise ValueError("poligono vazio")
    lat = sum(p[0] for p in poligono) / len(poligono)
    lon = sum(p[1] for p in poligono) / len(poligono)
    return [lat, lon]


@dataclass
class RegionalAlert:
    alerta_id: str
    estado: AlertaEstado
    reconhecido: bool
    area_afetada: str
    fora_de_foco: bool
    visivel_no_mapa: bool
    causa_raiz: str
    regra_disparada: str
    qtd_consumidores_abertura: int
    qtd_consumidores_restabelecimento: int | None
    poligono: list[list[float]] | None
    poligono_ultimo: list[list[float]] | None
    marcador: list[float] | None
    id_alarme_abertura: int
    id_alarme_restabelecimento: int | None
    ts_abertura_src: datetime
    ts_restabelecimento_src: datetime | None
    duracao_s: float | None
    rx_abertura_iso: datetime
    atualizacoes: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "alerta_id": self.alerta_id,
            "tipo": "REGIONAL",
            "uri": "105/1",
            "estado": self.estado,
            "reconhecido": self.reconhecido,
            "area_afetada": self.area_afetada,
            "fora_de_foco": self.fora_de_foco,
            "visivel_no_mapa": self.visivel_no_mapa,
            "causa_raiz": self.causa_raiz,
            "regra_disparada": self.regra_disparada,
            "qtd_consumidores_abertura": self.qtd_consumidores_abertura,
            "qtd_consumidores_restabelecimento": self.qtd_consumidores_restabelecimento,
            "poligono": deepcopy(self.poligono),
            "poligono_ultimo": deepcopy(self.poligono_ultimo),
            "marcador": deepcopy(self.marcador),
            "id_alarme_abertura": self.id_alarme_abertura,
            "id_alarme_restabelecimento": self.id_alarme_restabelecimento,
            "ts_abertura_src": _utc_iso(self.ts_abertura_src),
            "ts_restabelecimento_src": (
                _utc_iso(self.ts_restabelecimento_src)
                if self.ts_restabelecimento_src
                else None
            ),
            "duracao_s": self.duracao_s,
            "rx_abertura_iso": _utc_iso(self.rx_abertura_iso),
            "atualizacoes": self.atualizacoes,
        }


@dataclass
class OscilacaoAlert:
    alerta_id: str
    reconhecido: bool
    id_consumidor: int
    area_afetada: str | None
    fora_de_foco: bool
    causa_raiz: str
    regra_disparada: str
    frequencia_quedas: int
    ocorrencias: int
    ultimo_id_alarme: int
    ts_src: datetime
    rx_iso: datetime
    estado: AlertaEstado = "ATIVO"

    def to_dict(self) -> dict[str, Any]:
        # Sem marcador / poligono / visivel_no_mapa (D5).
        return {
            "alerta_id": self.alerta_id,
            "tipo": "OSCILACAO",
            "uri": "105/2",
            "estado": self.estado,
            "reconhecido": self.reconhecido,
            "id_consumidor": self.id_consumidor,
            "area_afetada": self.area_afetada,
            "fora_de_foco": self.fora_de_foco,
            "causa_raiz": self.causa_raiz,
            "regra_disparada": self.regra_disparada,
            "frequencia_quedas": self.frequencia_quedas,
            "ocorrencias": self.ocorrencias,
            "ultimo_id_alarme": self.ultimo_id_alarme,
            "ts_src": _utc_iso(self.ts_src),
            "rx_iso": _utc_iso(self.rx_iso),
        }


def _iso_or_none(value: datetime | None) -> str | None:
    return _utc_iso(value) if value is not None else None


def _parse_iso(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return None


def _campo(item: Any, nome: str) -> Any:
    """Lê um campo de um dict ou de um objeto (modelo Pydantic)."""
    if isinstance(item, dict):
        return item.get(nome)
    return getattr(item, nome, None)


@dataclass
class ProtecaoAlert:
    alerta_id: str
    reconhecido: bool
    idMU: int
    tipo_falha: str
    status_evento: str
    repeticoes: int
    ts_inicio_src: datetime | None
    ts_fim_src: datetime | None
    rx_inicio_iso: datetime | None
    rx_fim_iso: datetime | None
    estado: AlertaEstado = "ATIVO"

    def to_dict(self) -> dict[str, Any]:
        # Sem marcador / poligono / visivel_no_mapa.
        return {
            "alerta_id": self.alerta_id,
            "tipo": "PROTECAO",
            "uri": "102/1",
            "estado": self.estado,
            "reconhecido": self.reconhecido,
            "idMU": self.idMU,
            "tipo_falha": self.tipo_falha,
            "status_evento": self.status_evento,
            "repeticoes": self.repeticoes,
            "ts_inicio_src": _iso_or_none(self.ts_inicio_src),
            "ts_fim_src": _iso_or_none(self.ts_fim_src),
            "rx_inicio_iso": _iso_or_none(self.rx_inicio_iso),
            "rx_fim_iso": _iso_or_none(self.rx_fim_iso),
        }


@dataclass
class AtuacaoAlert:
    alerta_id: str
    reconhecido: bool
    id_rele: int
    estado_comandado: str
    estado_atual: str
    ts_src: datetime | None
    rx_iso: datetime
    estado: AlertaEstado = "ATIVO"

    def to_dict(self) -> dict[str, Any]:
        # Sem marcador / poligono / visivel_no_mapa.
        return {
            "alerta_id": self.alerta_id,
            "tipo": "ATUACAO",
            "uri": "106/3",
            "estado": self.estado,
            "reconhecido": self.reconhecido,
            "id_rele": self.id_rele,
            "estado_comandado": self.estado_comandado,
            "estado_atual": self.estado_atual,
            "ts_src": _iso_or_none(self.ts_src),
            "rx_iso": _utc_iso(self.rx_iso),
        }


@dataclass
class MedicaoMUState:
    idMU: int
    idAtivo: str
    ultimo_rx_iso: datetime
    pacotes: int = 0
    ultimo: dict[str, Any] = field(default_factory=dict)
    janela: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=50))
    alteracao: dict[str, Any] | None = None
    last_alteracao_pair: tuple[str, str] | None = None
    last_alteracao_soe_mono: float | None = None

    def to_dict(self, *, incluir_janela: bool = True) -> dict[str, Any]:
        return {
            "idMU": self.idMU,
            "idAtivo": self.idAtivo,
            "ultimo_rx_iso": _utc_iso(self.ultimo_rx_iso),
            "pacotes": self.pacotes,
            "ultimo": deepcopy(self.ultimo),
            "janela": [deepcopy(s) for s in self.janela] if incluir_janela else [],
            "alteracao": deepcopy(self.alteracao),
        }


@dataclass
class AtuadorState:
    id_rele: int
    idMU: int | None = None
    estado_atual: str | None = None
    estado_comandado: str | None = None
    falha_atuacao: bool = False
    ultimo_rx_iso: datetime | None = None
    sem_comunicacao: bool = False
    comando_pendente: dict[str, Any] | None = None
    ultimo_comando: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id_rele": self.id_rele,
            "idMU": self.idMU,
            "estado_atual": self.estado_atual,
            "estado_comandado": self.estado_comandado,
            "falha_atuacao": self.falha_atuacao,
            "ultimo_rx_iso": _iso_or_none(self.ultimo_rx_iso),
            "sem_comunicacao": self.sem_comunicacao,
            "comando_pendente": deepcopy(self.comando_pendente),
            "ultimo_comando": deepcopy(self.ultimo_comando),
        }


@dataclass
class SoeRecord:
    soe_id: int
    rx_iso: datetime
    ts_src: datetime | None
    uri: str
    id_alarme: int | None
    codigo_evento: int | None
    area_afetada: str | None
    status: str
    motivo: str
    alerta_id: str | None
    mensagem: str
    copias: int
    lat_proc_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "soe_id": self.soe_id,
            "rx_iso": _utc_iso(self.rx_iso),
            "ts_src": _utc_iso(self.ts_src) if self.ts_src else None,
            "uri": self.uri,
            "id_alarme": self.id_alarme,
            "codigo_evento": self.codigo_evento,
            "area_afetada": self.area_afetada,
            "status": self.status,
            "motivo": self.motivo,
            "alerta_id": self.alerta_id,
            "mensagem": self.mensagem,
            "copias": self.copias,
            "lat_proc_ms": self.lat_proc_ms,
        }


@dataclass
class OutroModulo:
    count: int = 0
    taxa_pps: float = 0.0
    ultimo_rx_iso: datetime | None = None
    ultimo_payload: dict[str, Any] | None = None
    _window: deque[float] = field(default_factory=lambda: deque(maxlen=200))

    def to_dict(self) -> dict[str, Any]:
        payload = self.ultimo_payload
        preview: dict[str, Any] | str | None = payload
        if isinstance(payload, dict):
            text = str(payload)
            if len(text) > 2048:
                preview = text[:2048]
        return {
            "count": self.count,
            "taxa_pps": self.taxa_pps,
            "ultimo_rx_iso": _utc_iso(self.ultimo_rx_iso) if self.ultimo_rx_iso else None,
            "ultimo_payload": preview,
        }


class StateStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.lock = threading.Lock()
        self.seq = 0
        self._soe_seq = 0
        self.ativo_por_area: dict[str, RegionalAlert] = {}
        self.ultimo_id_por_area: dict[str, int] = {}
        self.alertas_regionais: dict[str, RegionalAlert] = {}
        self.alertas_oscilacao: dict[str, OscilacaoAlert] = {}
        self.medicao_por_mu: dict[str, MedicaoMUState] = {}
        self.filtragem_mod4: dict[str, Any] | None = None
        self.atuadores: dict[str, AtuadorState] = {}
        self._cmd_last_mono: dict[int, float] = {}
        self._configured_reles: set[int] = set()
        self._load_atuadores_config()
        self.alertas_protecao: dict[str, ProtecaoAlert] = {}
        self.alertas_atuacao: dict[str, AtuacaoAlert] = {}
        self._medicao_pendentes: dict[tuple[int, str], dict[str, Any]] = {}
        self.comando_medicao: dict[str, Any] | None = None
        self.soe: deque[SoeRecord] = deque(maxlen=self.settings.historico_max)
        self.diagnostico: deque[dict[str, Any]] = deque(maxlen=200)
        self.outros_modulos: dict[str, OutroModulo] = {}
        self.started_mono = time.monotonic()
        self.metricas: dict[str, Any] = {
            "rx_total": 0,
            "rx_bytes": 0,
            "processados": 0,
            "duplicados_descartados": 0,
            "invalidos": 0,
            "invalidos_por_motivo": {},
            "ignorados": 0,
            "ignorados_por_motivo": {},
            "por_uri": {},
            "fila_rx_profundidade": {"atual": 0, "max": 0},
            "fila_descartes": 0,
            "eventos_com_1_2_3_copias": {"1": 0, "2": 0, "3": 0},
            "pacotes_por_s": 0.0,
            "clientes_ws": 0,
            "ws_desconexoes_por_fila_cheia": 0,
            "lock_hold_us": {"p99": 0.0, "max": 0.0},
            "loop_lag_ms": {"p99": 0.0, "max": 0.0},
            "violacoes_deadline": 0,
            "eco_enviados": 0,
            "comandos_enviados": 0,
            "comandos_confirmados": 0,
            "comandos_sem_confirmacao": 0,
            "falhas_atuacao": 0,
            "mod4_sem_comunicacao": 0,
        }
        self._lock_hold_samples: deque[float] = deque(maxlen=2048)
        self._rx_times: deque[float] = deque(maxlen=2048)

    def _load_atuadores_config(self) -> None:
        """Registra os relés configurados (JSON: lista de {id_rele, idMU})."""
        self._configured_reles = set()
        caminho = Path(self.settings.atuadores_file)
        if not caminho.is_absolute():
            caminho = PROJECT_ROOT / caminho
        try:
            bruto = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("atuadores_file inválido ou ausente (%s): %s", caminho, exc)
            return
        if not isinstance(bruto, list):
            logger.warning("atuadores_file %s: esperado uma lista JSON", caminho)
            return
        for entrada in bruto:
            if not isinstance(entrada, dict):
                logger.warning("atuadores_file: entrada ignorada: %r", entrada)
                continue
            id_rele = entrada.get("id_rele")
            id_mu = entrada.get("idMU")
            if isinstance(id_rele, bool) or not isinstance(id_rele, int):
                logger.warning("atuadores_file: id_rele inválido: %r", entrada)
                continue
            if isinstance(id_mu, bool) or not isinstance(id_mu, (int, type(None))):
                logger.warning("atuadores_file: idMU inválido: %r", entrada)
                continue
            self.atuadores[str(id_rele)] = AtuadorState(id_rele=id_rele, idMU=id_mu)
            self._configured_reles.add(id_rele)

    def reset(self) -> int:
        with self.lock:
            self.seq += 1
            seq = self.seq
            self._soe_seq = 0
            self.ativo_por_area.clear()
            self.ultimo_id_por_area.clear()
            self.alertas_regionais.clear()
            self.alertas_oscilacao.clear()
            self.medicao_por_mu.clear()
            self.filtragem_mod4 = None
            self.atuadores.clear()
            self._cmd_last_mono.clear()
            self._load_atuadores_config()
            self.alertas_protecao.clear()
            self.alertas_atuacao.clear()
            self._medicao_pendentes.clear()
            self.comando_medicao = None
            self.soe.clear()
            self.diagnostico.clear()
            self.outros_modulos.clear()
            for key in list(self.metricas.keys()):
                if key in {
                    "invalidos_por_motivo",
                    "ignorados_por_motivo",
                    "por_uri",
                    "fila_rx_profundidade",
                    "eventos_com_1_2_3_copias",
                    "lock_hold_us",
                    "loop_lag_ms",
                }:
                    continue
                if isinstance(self.metricas[key], (int, float)):
                    self.metricas[key] = 0 if isinstance(self.metricas[key], int) else 0.0
            self.metricas["invalidos_por_motivo"] = {}
            self.metricas["ignorados_por_motivo"] = {}
            self.metricas["por_uri"] = {}
            self.metricas["fila_rx_profundidade"] = {"atual": 0, "max": 0}
            self.metricas["eventos_com_1_2_3_copias"] = {"1": 0, "2": 0, "3": 0}
            self.metricas["lock_hold_us"] = {"p99": 0.0, "max": 0.0}
            self.metricas["loop_lag_ms"] = {"p99": 0.0, "max": 0.0}
            for key in (
                "eco_enviados",
                "comandos_enviados",
                "comandos_confirmados",
                "comandos_sem_confirmacao",
                "falhas_atuacao",
                "mod4_sem_comunicacao",
            ):
                self.metricas[key] = 0
            self._lock_hold_samples.clear()
            self._rx_times.clear()
            self.started_mono = time.monotonic()
            return seq

    def _bump_seq(self) -> int:
        self.seq += 1
        return self.seq

    def _inc_motivo(self, bag: str, motivo: str) -> None:
        bucket: dict[str, int] = self.metricas[bag]
        bucket[motivo] = bucket.get(motivo, 0) + 1

    def record_rx(self, nbytes: int) -> None:
        with self.lock:
            self.metricas["rx_total"] += 1
            self.metricas["rx_bytes"] += nbytes
            self._rx_times.append(time.monotonic())
            self._refresh_pacotes_por_s_unlocked()

    def refresh_pacotes_por_s(self) -> None:
        """Recalcula a taxa mesmo sem novos pacotes (decai a 0)."""
        with self.lock:
            self._refresh_pacotes_por_s_unlocked()

    def _refresh_pacotes_por_s_unlocked(self) -> None:
        now = time.monotonic()
        cutoff = now - 1.0
        while self._rx_times and self._rx_times[0] < cutoff:
            self._rx_times.popleft()
        self.metricas["pacotes_por_s"] = float(len(self._rx_times))

    def note_lock_hold(self, hold_us: float) -> None:
        self._lock_hold_samples.append(hold_us)
        samples = sorted(self._lock_hold_samples)
        if samples:
            idx = max(0, int(len(samples) * 0.99) - 1)
            self.metricas["lock_hold_us"] = {
                "p99": samples[idx],
                "max": samples[-1],
            }

    def add_diagnostico(self, entry: dict[str, Any]) -> None:
        self.diagnostico.appendleft(entry)

    def add_soe(
        self,
        *,
        rx_iso: datetime,
        ts_src: datetime | None,
        uri: str,
        id_alarme: int | None,
        codigo_evento: int | None,
        area_afetada: str | None,
        status: str,
        motivo: str,
        alerta_id: str | None,
        mensagem: str,
        copias: int,
        lat_proc_ms: float,
    ) -> SoeRecord:
        self._soe_seq += 1
        rec = SoeRecord(
            soe_id=self._soe_seq,
            rx_iso=rx_iso,
            ts_src=ts_src,
            uri=uri,
            id_alarme=id_alarme,
            codigo_evento=codigo_evento,
            area_afetada=area_afetada,
            status=status,
            motivo=motivo,
            alerta_id=alerta_id,
            mensagem=mensagem,
            copias=copias,
            lat_proc_ms=lat_proc_ms,
        )
        self.soe.appendleft(rec)
        return rec

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return self._snapshot_unlocked()

    def _snapshot_unlocked(self) -> dict[str, Any]:
        alertas: list[dict[str, Any]] = []
        for reg in self.alertas_regionais.values():
            alertas.append(reg.to_dict())
        for osc in self.alertas_oscilacao.values():
            alertas.append(osc.to_dict())
        for prot in self.alertas_protecao.values():
            alertas.append(prot.to_dict())
        for atu in self.alertas_atuacao.values():
            alertas.append(atu.to_dict())
        medicao = {
            chave: mu.to_dict(incluir_janela=True)
            for chave, mu in self.medicao_por_mu.items()
        }
        atuadores = {chave: at.to_dict() for chave, at in self.atuadores.items()}
        soe = [s.to_dict() for s in list(self.soe)[: self.settings.api_soe_limit]]
        outros = {uri: info.to_dict() for uri, info in self.outros_modulos.items()}
        return {
            "seq": self.seq,
            "config": {
                "zona_foco": self.settings.zona_foco,
                "centro": centro_mapa_foco(),
                "zoom": self.settings.mapa_zoom_inicial,
                "politica_outras_zonas": self.settings.outras_zonas_politica,
                "deadline_alarme_ms": self.settings.deadline_alarme_ms,
            },
            "alertas": alertas,
            "soe": soe,
            "outros_modulos": outros,
            "medicao_por_mu": medicao,
            "filtragem_mod4": deepcopy(self.filtragem_mod4),
            "atuadores": atuadores,
            "comando_medicao": deepcopy(self.comando_medicao),
            "metricas": deepcopy(self.metricas),
        }

    def acknowledge(self, alerta_id: str) -> dict[str, Any] | None:
        with self.lock:
            if alerta_id in self.alertas_regionais:
                reg = self.alertas_regionais[alerta_id]
                reg.reconhecido = True
                self._bump_seq()
                return reg.to_dict()
            if alerta_id in self.alertas_oscilacao:
                osc = self.alertas_oscilacao[alerta_id]
                osc.reconhecido = True
                self._bump_seq()
                return osc.to_dict()
            if alerta_id in self.alertas_protecao:
                prot = self.alertas_protecao[alerta_id]
                prot.reconhecido = True
                self._bump_seq()
                return prot.to_dict()
            if alerta_id in self.alertas_atuacao:
                atu = self.alertas_atuacao[alerta_id]
                atu.reconhecido = True
                self._bump_seq()
                return atu.to_dict()
            return None

    def apply_regional_abertura(
        self,
        *,
        id_alarme: int,
        area: str,
        causa_raiz: str,
        regra: str,
        qtd: int,
        poligono: list[list[float]],
        ts_src: datetime,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        politica = self.settings.outras_zonas_politica
        fora = area != self.settings.zona_foco
        if politica == "ignore" and fora:
            self.metricas["ignorados"] += 1
            self._inc_motivo("ignorados_por_motivo", "ZONA_FORA_DE_FOCO")
            self.add_diagnostico(
                {
                    "status": "IGNORADO",
                    "motivo": "ZONA_FORA_DE_FOCO",
                    "uri": "105/1",
                    "id_alarme": id_alarme,
                    "area_afetada": area,
                }
            )
            return {
                "status": "IGNORADO",
                "motivo": "ZONA_FORA_DE_FOCO",
                "changed": False,
                "soe": None,
                "alerta": None,
                "seq": self.seq,
            }

        if id_alarme < self.ultimo_id_por_area.get(area, 0):
            self.metricas["ignorados"] += 1
            self._inc_motivo("ignorados_por_motivo", "OBSOLETO_FORA_DE_ORDEM")
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=ts_src,
                uri="105/1",
                id_alarme=id_alarme,
                codigo_evento=1,
                area_afetada=area,
                status="IGNORADO",
                motivo="OBSOLETO_FORA_DE_ORDEM",
                alerta_id=None,
                mensagem=f"Evento obsoleto fora de ordem em {area}",
                copias=copias,
                lat_proc_ms=lat_proc_ms,
            )
            self.add_diagnostico(soe.to_dict())
            return {
                "status": "IGNORADO",
                "motivo": "OBSOLETO_FORA_DE_ORDEM",
                "changed": False,
                "soe": soe.to_dict(),
                "alerta": None,
                "seq": self.seq,
                "alerta_id": None,
            }

        visivel = (not fora) or (politica == "show_all")
        ativo = self.ativo_por_area.get(area)
        marcador = centroide_poligono(poligono)

        if ativo is None:
            alerta = RegionalAlert(
                alerta_id=f"REG-{id_alarme}",
                estado="ATIVO",
                reconhecido=False,
                area_afetada=area,
                fora_de_foco=fora,
                visivel_no_mapa=visivel,
                causa_raiz=causa_raiz,
                regra_disparada=regra,
                qtd_consumidores_abertura=qtd,
                qtd_consumidores_restabelecimento=None,
                poligono=deepcopy(poligono),
                poligono_ultimo=None,
                marcador=marcador,
                id_alarme_abertura=id_alarme,
                id_alarme_restabelecimento=None,
                ts_abertura_src=ts_src,
                ts_restabelecimento_src=None,
                duracao_s=None,
                rx_abertura_iso=rx_iso,
                atualizacoes=0,
            )
            self.ativo_por_area[area] = alerta
            self.alertas_regionais[alerta.alerta_id] = alerta
            motivo = "REGIONAL_ABERTO"
            mensagem = f"{causa_raiz} em {area} ({qtd} consumidores)"
        else:
            ativo.poligono = deepcopy(poligono)
            ativo.marcador = marcador
            ativo.qtd_consumidores_abertura = qtd
            ativo.causa_raiz = causa_raiz
            ativo.regra_disparada = regra
            ativo.ts_abertura_src = ts_src
            ativo.atualizacoes += 1
            ativo.fora_de_foco = fora
            ativo.visivel_no_mapa = visivel
            alerta = ativo
            motivo = "REGIONAL_ATUALIZADO"
            mensagem = f"Atualização regional em {area} ({qtd} consumidores)"

        self.ultimo_id_por_area[area] = id_alarme
        seq = self._bump_seq()
        self.metricas["processados"] += 1
        soe = self.add_soe(
            rx_iso=rx_iso,
            ts_src=ts_src,
            uri="105/1",
            id_alarme=id_alarme,
            codigo_evento=1,
            area_afetada=area,
            status="PROCESSADO",
            motivo=motivo,
            alerta_id=alerta.alerta_id,
            mensagem=mensagem,
            copias=copias,
            lat_proc_ms=lat_proc_ms,
        )
        return {
            "status": "PROCESSADO",
            "motivo": motivo,
            "changed": True,
            "soe": soe.to_dict(),
            "alerta": alerta.to_dict(),
            "seq": seq,
            "alerta_id": alerta.alerta_id,
        }

    def apply_regional_restabelecimento(
        self,
        *,
        id_alarme: int,
        area: str,
        causa_raiz: str,
        regra: str,
        qtd: int,
        poligono: list[list[float]] | None,
        ts_src: datetime,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        politica = self.settings.outras_zonas_politica
        fora = area != self.settings.zona_foco
        if politica == "ignore" and fora:
            self.metricas["ignorados"] += 1
            self._inc_motivo("ignorados_por_motivo", "ZONA_FORA_DE_FOCO")
            self.add_diagnostico(
                {
                    "status": "IGNORADO",
                    "motivo": "ZONA_FORA_DE_FOCO",
                    "uri": "105/1",
                    "id_alarme": id_alarme,
                    "area_afetada": area,
                }
            )
            return {
                "status": "IGNORADO",
                "motivo": "ZONA_FORA_DE_FOCO",
                "changed": False,
                "soe": None,
                "alerta": None,
                "seq": self.seq,
            }

        if id_alarme < self.ultimo_id_por_area.get(area, 0):
            self.metricas["ignorados"] += 1
            self._inc_motivo("ignorados_por_motivo", "OBSOLETO_FORA_DE_ORDEM")
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=ts_src,
                uri="105/1",
                id_alarme=id_alarme,
                codigo_evento=0,
                area_afetada=area,
                status="IGNORADO",
                motivo="OBSOLETO_FORA_DE_ORDEM",
                alerta_id=None,
                mensagem=f"Restabelecimento obsoleto em {area}",
                copias=copias,
                lat_proc_ms=lat_proc_ms,
            )
            self.add_diagnostico(soe.to_dict())
            return {
                "status": "IGNORADO",
                "motivo": "OBSOLETO_FORA_DE_ORDEM",
                "changed": False,
                "soe": soe.to_dict(),
                "alerta": None,
                "seq": self.seq,
            }

        ativo = self.ativo_por_area.get(area)
        if ativo is None:
            self.ultimo_id_por_area[area] = max(
                self.ultimo_id_por_area.get(area, 0), id_alarme
            )
            self.metricas["processados"] += 1
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=ts_src,
                uri="105/1",
                id_alarme=id_alarme,
                codigo_evento=0,
                area_afetada=area,
                status="PROCESSADO",
                motivo="RESTABELECIMENTO_SEM_ABERTURA",
                alerta_id=None,
                mensagem=f"Restabelecimento sem abertura em {area}",
                copias=copias,
                lat_proc_ms=lat_proc_ms,
            )
            # Sem bump de seq de alerta (sem mudança de alertas), mas SOE mudou.
            seq = self._bump_seq()
            return {
                "status": "PROCESSADO",
                "motivo": "RESTABELECIMENTO_SEM_ABERTURA",
                "changed": True,
                "soe": soe.to_dict(),
                "alerta": None,
                "seq": seq,
                "alerta_id": None,
            }

        ativo.estado = "NORMALIZADO"
        ativo.poligono_ultimo = deepcopy(ativo.poligono or poligono)
        ativo.poligono = None
        ativo.qtd_consumidores_restabelecimento = qtd
        ativo.id_alarme_restabelecimento = id_alarme
        ativo.ts_restabelecimento_src = ts_src
        ativo.duracao_s = max(
            0.0, (ts_src - ativo.ts_abertura_src).total_seconds()
        )
        ativo.causa_raiz = causa_raiz
        ativo.regra_disparada = regra
        self.ativo_por_area.pop(area, None)
        self.ultimo_id_por_area[area] = id_alarme
        seq = self._bump_seq()
        self.metricas["processados"] += 1
        soe = self.add_soe(
            rx_iso=rx_iso,
            ts_src=ts_src,
            uri="105/1",
            id_alarme=id_alarme,
            codigo_evento=0,
            area_afetada=area,
            status="PROCESSADO",
            motivo="REGIONAL_NORMALIZADO",
            alerta_id=ativo.alerta_id,
            mensagem=f"Restabelecimento em {area} ({qtd} consumidores)",
            copias=copias,
            lat_proc_ms=lat_proc_ms,
        )
        return {
            "status": "PROCESSADO",
            "motivo": "REGIONAL_NORMALIZADO",
            "changed": True,
            "soe": soe.to_dict(),
            "alerta": ativo.to_dict(),
            "seq": seq,
            "alerta_id": ativo.alerta_id,
        }

    def apply_oscilacao(
        self,
        *,
        id_alarme: int,
        id_consumidor: int,
        causa_raiz: str,
        regra: str,
        frequencia_quedas: int,
        ts_src: datetime,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        zona = zona_por_consumidor(id_consumidor)
        area = zona.codigo if zona else None
        fora = (area is None) or (area != self.settings.zona_foco)
        politica = self.settings.outras_zonas_politica

        if politica == "ignore" and fora:
            self.metricas["ignorados"] += 1
            self._inc_motivo("ignorados_por_motivo", "ZONA_FORA_DE_FOCO")
            self.add_diagnostico(
                {
                    "status": "IGNORADO",
                    "motivo": "ZONA_FORA_DE_FOCO",
                    "uri": "105/2",
                    "id_alarme": id_alarme,
                    "id_consumidor": id_consumidor,
                }
            )
            return {
                "status": "IGNORADO",
                "motivo": "ZONA_FORA_DE_FOCO",
                "changed": False,
                "soe": None,
                "alerta": None,
                "seq": self.seq,
            }

        alerta_id = f"OSC-{id_consumidor}"
        existing = self.alertas_oscilacao.get(alerta_id)
        if existing is None:
            alerta = OscilacaoAlert(
                alerta_id=alerta_id,
                reconhecido=False,
                id_consumidor=id_consumidor,
                area_afetada=area,
                fora_de_foco=fora,
                causa_raiz=causa_raiz,
                regra_disparada=regra,
                frequencia_quedas=frequencia_quedas,
                ocorrencias=1,
                ultimo_id_alarme=id_alarme,
                ts_src=ts_src,
                rx_iso=rx_iso,
            )
            self.alertas_oscilacao[alerta_id] = alerta
        else:
            existing.frequencia_quedas = frequencia_quedas
            existing.ocorrencias += 1
            existing.ts_src = ts_src
            existing.rx_iso = rx_iso
            existing.ultimo_id_alarme = id_alarme
            existing.causa_raiz = causa_raiz
            existing.regra_disparada = regra
            existing.area_afetada = area
            existing.fora_de_foco = fora
            alerta = existing

        seq = self._bump_seq()
        self.metricas["processados"] += 1
        soe = self.add_soe(
            rx_iso=rx_iso,
            ts_src=ts_src,
            uri="105/2",
            id_alarme=id_alarme,
            codigo_evento=3,
            area_afetada=area,
            status="PROCESSADO",
            motivo="OSCILACAO_REGISTRADA",
            alerta_id=alerta.alerta_id,
            mensagem=(
                f"Oscilação consumidor {id_consumidor} "
                f"(freq={frequencia_quedas})"
            ),
            copias=copias,
            lat_proc_ms=lat_proc_ms,
        )
        return {
            "status": "PROCESSADO",
            "motivo": "OSCILACAO_REGISTRADA",
            "changed": True,
            "soe": soe.to_dict(),
            "alerta": alerta.to_dict(),
            "seq": seq,
            "alerta_id": alerta.alerta_id,
        }

    # ------------------------------------------------------------------
    # Etapa A — recepção dos módulos 1, 2, 4 e 6.
    # Métodos chamados com o lock já retido pelo handler (não tomam o lock).
    # ------------------------------------------------------------------

    def _ignorar_limite(
        self, *, motivo: str, uri: str, extra: dict[str, Any]
    ) -> dict[str, Any]:
        self.metricas["ignorados"] += 1
        self._inc_motivo("ignorados_por_motivo", motivo)
        self.add_diagnostico(
            {"status": "IGNORADO", "motivo": motivo, "uri": uri, **extra}
        )
        return {
            "status": "IGNORADO",
            "motivo": motivo,
            "changed": False,
            "soe": None,
            "alerta": None,
            "seq": self.seq,
            "alerta_id": None,
        }

    def apply_medicao(
        self,
        *,
        uri: str,
        id_mu: int,
        id_ativo: str,
        medidas: list[Any],
        ts_src: datetime | None,
        variavel_descrepante: str | None,
        fase_descrepante: str | None,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        chave = str(id_mu)
        mu = self.medicao_por_mu.get(chave)
        if mu is None and len(self.medicao_por_mu) >= self.settings.max_mus:
            return self._ignorar_limite(
                motivo="LIMITE_MU", uri=uri, extra={"idMU": id_mu}
            )

        amostra: dict[str, Any] = {"ts_src": _utc_iso(ts_src or rx_iso)}
        for item in medidas:
            fase = _campo(item, "fase")
            amostra[str(fase)] = {
                "corrente": _campo(item, "corrente"),
                "tensao": _campo(item, "tensao"),
            }

        if mu is None:
            mu = MedicaoMUState(
                idMU=id_mu,
                idAtivo=id_ativo,
                ultimo_rx_iso=rx_iso,
                janela=deque(maxlen=self.settings.med_janela),
            )
            self.medicao_por_mu[chave] = mu
        mu.idAtivo = id_ativo
        mu.ultimo_rx_iso = rx_iso
        mu.ultimo = deepcopy(amostra)
        mu.janela.append(deepcopy(amostra))
        mu.pacotes += 1
        self.metricas["processados"] += 1

        soe_dict: dict[str, Any] | None = None
        if (
            uri == "99/2"
            and variavel_descrepante is not None
            and fase_descrepante is not None
        ):
            par = (variavel_descrepante, fase_descrepante)
            mu.alteracao = {
                "variavelDescrepante": variavel_descrepante,
                "faseDescrepante": fase_descrepante,
                "ts_src": _iso_or_none(ts_src),
            }
            agora = time.monotonic()
            ultimo_soe = mu.last_alteracao_soe_mono
            if par != mu.last_alteracao_pair and (
                ultimo_soe is None or (agora - ultimo_soe) >= 1.0
            ):
                mu.last_alteracao_pair = par
                mu.last_alteracao_soe_mono = agora
                soe = self.add_soe(
                    rx_iso=rx_iso,
                    ts_src=ts_src,
                    uri=uri,
                    id_alarme=None,
                    codigo_evento=None,
                    area_afetada=None,
                    status="PROCESSADO",
                    motivo="ALTERACAO_99_2",
                    alerta_id=None,
                    mensagem=(
                        f"MU {id_mu}: variável discrepante "
                        f"{variavel_descrepante} na fase {fase_descrepante}"
                    ),
                    copias=copias,
                    lat_proc_ms=lat_proc_ms,
                )
                soe_dict = soe.to_dict()

        if soe_dict is None:
            return {
                "status": "PROCESSADO",
                "motivo": "MEDICAO_REGISTRADA",
                "changed": False,
                "soe": None,
                "alerta": None,
                "seq": self.seq,
                "alerta_id": None,
            }
        seq = self._bump_seq()
        return {
            "status": "PROCESSADO",
            "motivo": "ALTERACAO_99_2",
            "changed": True,
            "soe": soe_dict,
            "alerta": None,
            "seq": seq,
            "alerta_id": None,
        }

    def apply_protecao(
        self,
        *,
        idMU: int,
        tipo_falha: str,
        status_evento: str,
        ts_src: datetime,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        alerta_id = f"PROT-{idMU}"
        existing = self.alertas_protecao.get(alerta_id)
        eh_fim = status_evento.strip().upper() == "FIM"
        self.metricas["processados"] += 1

        if eh_fim:
            if existing is None or existing.estado != "ATIVO":
                # FIM sem INICIO prévio: apenas SOE, sem estado fantasma.
                seq = self._bump_seq()
                soe = self.add_soe(
                    rx_iso=rx_iso,
                    ts_src=ts_src,
                    uri="102/1",
                    id_alarme=None,
                    codigo_evento=None,
                    area_afetada=None,
                    status="PROCESSADO",
                    motivo="PROTECAO_FIM_SEM_INICIO",
                    alerta_id=None,
                    mensagem=f"Proteção MU {idMU}: FIM sem INICIO ({tipo_falha})",
                    copias=copias,
                    lat_proc_ms=lat_proc_ms,
                )
                return {
                    "status": "PROCESSADO",
                    "motivo": "PROTECAO_FIM_SEM_INICIO",
                    "changed": True,
                    "soe": soe.to_dict(),
                    "alerta": None,
                    "seq": seq,
                    "alerta_id": None,
                }
            existing.estado = "NORMALIZADO"
            existing.status_evento = status_evento
            existing.tipo_falha = tipo_falha
            existing.ts_fim_src = ts_src
            existing.rx_fim_iso = rx_iso
            alerta = existing
            motivo = "PROTECAO_FIM"
            mensagem = f"Proteção MU {idMU} normalizada ({tipo_falha})"
        else:
            # INICIO (ou qualquer outro texto: aceito e tratado como ativação).
            if existing is None:
                alerta = ProtecaoAlert(
                    alerta_id=alerta_id,
                    reconhecido=False,
                    idMU=idMU,
                    tipo_falha=tipo_falha,
                    status_evento=status_evento,
                    repeticoes=1,
                    ts_inicio_src=ts_src,
                    ts_fim_src=None,
                    rx_inicio_iso=rx_iso,
                    rx_fim_iso=None,
                )
                self.alertas_protecao[alerta_id] = alerta
            else:
                if existing.estado == "NORMALIZADO":
                    existing.estado = "ATIVO"
                    existing.reconhecido = False
                    existing.ts_fim_src = None
                    existing.rx_fim_iso = None
                existing.repeticoes += 1
                existing.tipo_falha = tipo_falha
                existing.status_evento = status_evento
                existing.ts_inicio_src = ts_src
                existing.rx_inicio_iso = rx_iso
                alerta = existing
            motivo = "PROTECAO_INICIO"
            mensagem = f"Proteção MU {idMU} atuou: {tipo_falha}"

        seq = self._bump_seq()
        soe = self.add_soe(
            rx_iso=rx_iso,
            ts_src=ts_src,
            uri="102/1",
            id_alarme=None,
            codigo_evento=None,
            area_afetada=None,
            status="PROCESSADO",
            motivo=motivo,
            alerta_id=alerta.alerta_id,
            mensagem=mensagem,
            copias=copias,
            lat_proc_ms=lat_proc_ms,
        )
        return {
            "status": "PROCESSADO",
            "motivo": motivo,
            "changed": True,
            "soe": soe.to_dict(),
            "alerta": alerta.to_dict(),
            "seq": seq,
            "alerta_id": alerta.alerta_id,
        }

    def apply_filtragem_mod4(
        self,
        *,
        eventos_total: int,
        eventos_por_mu: list[Any],
        timestamp: datetime | None,
        rx_iso: datetime,
    ) -> dict[str, Any]:
        # Um novo 104/1 restabelece a comunicação (sem_comunicacao=False);
        # o contador mod4_sem_comunicacao é cumulativo e não é decrementado.
        self.filtragem_mod4 = {
            "eventos_total": eventos_total,
            "eventos_por_mu": [
                {"idMU": _campo(e, "idMU"), "qtd": _campo(e, "qtd")}
                for e in eventos_por_mu
            ],
            "timestamp": _iso_or_none(timestamp),
            "rx_iso": _utc_iso(rx_iso),
            "sem_comunicacao": False,
        }
        self.metricas["processados"] += 1
        # Nunca vai ao SOE nem gera evento por pacote (2 Hz); vai por telemetria.
        return {
            "status": "PROCESSADO",
            "motivo": "FILTRAGEM_REGISTRADA",
            "changed": False,
            "soe": None,
            "alerta": None,
            "seq": self.seq,
            "alerta_id": None,
        }

    def _atuador_ou_novo(self, id_rele: int) -> AtuadorState | None:
        """Retorna o atuador (auto-registrando com idMU=None) ou None no limite."""
        chave = str(id_rele)
        at = self.atuadores.get(chave)
        if at is not None:
            return at
        if len(self.atuadores) >= self.settings.max_reles:
            return None
        at = AtuadorState(id_rele=id_rele, idMU=None)
        self.atuadores[chave] = at
        return at

    def apply_atuador_estado(
        self,
        *,
        id_rele: int,
        estado_atual: str,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        at = self._atuador_ou_novo(id_rele)
        if at is None:
            return self._ignorar_limite(
                motivo="LIMITE_RELE", uri="106/2", extra={"id_rele": id_rele}
            )

        anterior = at.estado_atual
        mudou_estado = anterior != estado_atual
        estava_sem_comunicacao = at.sem_comunicacao
        at.estado_atual = estado_atual
        at.ultimo_rx_iso = rx_iso
        at.sem_comunicacao = False
        self.metricas["processados"] += 1

        alerta_dict: dict[str, Any] | None = None
        alerta_id: str | None = None
        falha_limpa = False
        if at.falha_atuacao and estado_atual == at.estado_comandado:
            at.falha_atuacao = False
            falha_limpa = True
            alerta = self.alertas_atuacao.get(f"ATU-{id_rele}")
            if alerta is not None:
                alerta.estado = "NORMALIZADO"
                alerta.estado_atual = estado_atual
                alerta_dict = alerta.to_dict()
                alerta_id = alerta.alerta_id

        confirmado = False
        pendente = at.comando_pendente
        if (
            pendente is not None
            and pendente.get("estado") == "PENDENTE"
            and _COMANDO_ALVO.get(str(pendente.get("comando"))) == estado_atual
        ):
            self._encerrar_pendente(at, "CONFIRMADO", rx_iso)
            self.metricas["comandos_confirmados"] += 1
            confirmado = True

        if not (mudou_estado or falha_limpa or estava_sem_comunicacao or confirmado):
            return {
                "status": "PROCESSADO",
                "motivo": "ATUADOR_ESTADO_SEM_MUDANCA",
                "changed": False,
                "soe": None,
                "alerta": None,
                "seq": self.seq,
                "alerta_id": None,
            }

        seq = self._bump_seq()
        soe_dict: dict[str, Any] | None = None
        motivo = "ATUADOR_ESTADO"
        if mudou_estado:
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=None,
                uri="106/2",
                id_alarme=None,
                codigo_evento=None,
                area_afetada=None,
                status="PROCESSADO",
                motivo="ATUADOR_ESTADO",
                alerta_id=alerta_id,
                mensagem=f"Relé {id_rele}: {anterior or 'DESCONHECIDO'} → {estado_atual}",
                copias=copias,
                lat_proc_ms=lat_proc_ms,
            )
            soe_dict = soe.to_dict()
        elif falha_limpa:
            motivo = "ATUADOR_FALHA_LIMPA"
        else:
            motivo = "ATUADOR_COMUNICACAO_RESTABELECIDA"
        soe_estado = soe_dict
        if confirmado:
            soe_conf = self.add_soe(
                rx_iso=rx_iso,
                ts_src=None,
                uri="106/2",
                id_alarme=None,
                codigo_evento=None,
                area_afetada=None,
                status="PROCESSADO",
                motivo="COMANDO_CONFIRMADO",
                alerta_id=alerta_id,
                mensagem=f"Relé {id_rele}: comando confirmado ({estado_atual})",
                copias=copias,
                lat_proc_ms=lat_proc_ms,
            )
            soe_dict = soe_conf.to_dict()
            motivo = "COMANDO_CONFIRMADO"
        return {
            "status": "PROCESSADO",
            "motivo": motivo,
            "changed": True,
            "soe": soe_dict,
            "soe_estado": soe_estado if confirmado else None,
            "alerta": alerta_dict,
            "seq": seq,
            "alerta_id": alerta_id,
        }

    def apply_atuador_falha(
        self,
        *,
        id_rele: int,
        estado_comandado: str,
        estado_atual: str,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int = 1,
    ) -> dict[str, Any]:
        at = self._atuador_ou_novo(id_rele)
        if at is None:
            return self._ignorar_limite(
                motivo="LIMITE_RELE", uri="106/3", extra={"id_rele": id_rele}
            )

        at.falha_atuacao = True
        at.estado_comandado = estado_comandado
        at.estado_atual = estado_atual
        at.ultimo_rx_iso = rx_iso
        at.sem_comunicacao = False
        self.metricas["processados"] += 1
        self.metricas["falhas_atuacao"] += 1
        pendente = at.comando_pendente
        if pendente is not None and pendente.get("estado") == "PENDENTE":
            self._encerrar_pendente(at, "FALHA_ATUACAO", rx_iso)

        alerta_id = f"ATU-{id_rele}"
        existing = self.alertas_atuacao.get(alerta_id)
        if existing is None:
            alerta = AtuacaoAlert(
                alerta_id=alerta_id,
                reconhecido=False,
                id_rele=id_rele,
                estado_comandado=estado_comandado,
                estado_atual=estado_atual,
                ts_src=None,
                rx_iso=rx_iso,
            )
            self.alertas_atuacao[alerta_id] = alerta
        else:
            if existing.estado == "NORMALIZADO":
                existing.estado = "ATIVO"
                existing.reconhecido = False
            existing.estado_comandado = estado_comandado
            existing.estado_atual = estado_atual
            existing.rx_iso = rx_iso
            alerta = existing

        seq = self._bump_seq()
        soe = self.add_soe(
            rx_iso=rx_iso,
            ts_src=None,
            uri="106/3",
            id_alarme=None,
            codigo_evento=None,
            area_afetada=None,
            status="PROCESSADO",
            motivo="ATUADOR_FALHA",
            alerta_id=alerta_id,
            mensagem=(
                f"Falha de atuação do relé {id_rele}: comandado "
                f"{estado_comandado}, atual {estado_atual}"
            ),
            copias=copias,
            lat_proc_ms=lat_proc_ms,
        )
        return {
            "status": "PROCESSADO",
            "motivo": "ATUADOR_FALHA",
            "changed": True,
            "soe": soe.to_dict(),
            "alerta": alerta.to_dict(),
            "seq": seq,
            "alerta_id": alerta_id,
        }

    def _evento_silencio(
        self, acao: str, seq: int, soe: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        return {
            "type": "evento",
            "seq": seq,
            "server_ts_ms": time.time() * 1000.0,
            "t_rx_server_ms": None,
            "lat_proc_ms": None,
            "acao": acao,
            "alerta": None,
            "soe": soe,
        }

    def _encerrar_pendente(
        self, at: AtuadorState, estado: str, rx_iso: datetime
    ) -> None:
        """Move o comando pendente para ultimo_comando com o estado final."""
        pendente = at.comando_pendente
        if pendente is None:
            return
        final = deepcopy(pendente)
        final["estado"] = estado
        final["resolvido_iso"] = _utc_iso(rx_iso)
        at.ultimo_comando = final
        at.comando_pendente = None

    def note_eco(self, uri: str) -> dict[str, Any]:
        """Registra um eco enviado (chamado com o lock retido pelo handler)."""
        self.metricas["eco_enviados"] += 1
        self.metricas["processados"] += 1
        return {
            "status": "PROCESSADO",
            "motivo": "ECO_ENVIADO",
            "changed": False,
            "soe": None,
            "alerta": None,
            "seq": self.seq,
            "alerta_id": None,
        }

    def _evento_comando(
        self, acao: str, seq: int, soe: dict[str, Any]
    ) -> dict[str, Any]:
        return self._evento_silencio(acao, seq, soe)

    def prepare_comando_atuador(
        self, *, id_rele: int, comando: str, rx_iso: datetime
    ) -> dict[str, Any]:
        """Valida e registra um comando 106/1 (sem enviar UDP). Toma o lock."""
        rx_iso = _parse_iso(rx_iso) or datetime.now(UTC)
        if comando not in _COMANDO_ALVO:
            return {
                "ok": False,
                "http": 422,
                "detail": "comando deve ser ABRIR ou FECHAR",
            }
        with self.lock:
            at = self.atuadores.get(str(id_rele))
            if at is None:
                return {
                    "ok": False,
                    "http": 404,
                    "detail": f"id_rele {id_rele} desconhecido",
                }
            agora = time.monotonic()
            ultimo = self._cmd_last_mono.get(id_rele)
            minimo = self.settings.cmd_min_interval_ms / 1000.0
            if ultimo is not None and (agora - ultimo) < minimo:
                return {
                    "ok": False,
                    "http": 429,
                    "detail": "intervalo mínimo entre comandos não respeitado",
                }
            anterior = at.comando_pendente
            if anterior is not None and anterior.get("estado") == "PENDENTE":
                self._encerrar_pendente(at, "SUBSTITUIDO", rx_iso)
            at.estado_comandado = _COMANDO_ALVO[comando]
            at.comando_pendente = {
                "comando": comando,
                "enviado_iso": _utc_iso(rx_iso),
                "estado": "PENDENTE",
            }
            self.metricas["comandos_enviados"] += 1
            self._cmd_last_mono[id_rele] = agora
            seq = self._bump_seq()
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=None,
                uri="106/1",
                id_alarme=None,
                codigo_evento=None,
                area_afetada=None,
                status="ENVIADO",
                motivo="COMANDO_106_1",
                alerta_id=None,
                mensagem=f"Comando {comando} enviado ao relé {id_rele}",
                copias=1,
                lat_proc_ms=0.0,
            )
            soe_dict = soe.to_dict()
            return {
                "ok": True,
                "payload": {"URI": "106/1", "id_rele": id_rele, "comando": comando},
                "comando_pendente": deepcopy(at.comando_pendente),
                "seq": seq,
                "soe": soe_dict,
                "evento": self._evento_comando("COMANDO_ENVIADO", seq, soe_dict),
            }

    def prepare_comando_medicao(
        self, *, id_mu: int, parametro: str, valor: float | int, rx_iso: datetime
    ) -> dict[str, Any]:
        """Valida e registra um comando 100/11 (sem enviar UDP). Toma o lock."""
        rx_iso = _parse_iso(rx_iso) or datetime.now(UTC)
        if isinstance(id_mu, bool) or not isinstance(id_mu, int) or id_mu < 1:
            return {"ok": False, "http": 422, "detail": "idMU deve ser >= 1"}
        if not isinstance(parametro, str) or not 0 < len(parametro) <= 64:
            return {
                "ok": False,
                "http": 422,
                "detail": "parametro deve ter de 1 a 64 caracteres",
            }
        if (
            isinstance(valor, bool)
            or not isinstance(valor, (int, float))
            or not math.isfinite(float(valor))
        ):
            return {"ok": False, "http": 422, "detail": "valor deve ser finito"}
        with self.lock:
            chave = (id_mu, parametro)
            anterior = self._medicao_pendentes.get(chave)
            if anterior is not None and anterior.get("estado") == "PENDENTE":
                final_ant = deepcopy(anterior)
                final_ant["estado"] = "SUBSTITUIDO"
                final_ant["resolvido_iso"] = _utc_iso(rx_iso)
                if (
                    self.comando_medicao is not None
                    and self.comando_medicao.get("idMU") == id_mu
                    and self.comando_medicao.get("parametro") == parametro
                ):
                    self.comando_medicao = final_ant
            pendente = {
                "idMU": id_mu,
                "parametro": parametro,
                "valor": valor,
                "enviado_iso": _utc_iso(rx_iso),
                "estado": "PENDENTE",
            }
            self._medicao_pendentes[chave] = pendente
            self.comando_medicao = deepcopy(pendente)
            self.metricas["comandos_enviados"] += 1
            seq = self._bump_seq()
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=None,
                uri="100/11",
                id_alarme=None,
                codigo_evento=None,
                area_afetada=None,
                status="ENVIADO",
                motivo="PARAMETRO_100_11",
                alerta_id=None,
                mensagem=f"Parâmetro {parametro}={valor} enviado à MU {id_mu}",
                copias=1,
                lat_proc_ms=0.0,
            )
            soe_dict = soe.to_dict()
            # reconhecimento nunca vem da requisição REST — sempre False no UDP.
            payload = Payload100_11(
                URI="100/11",
                idMU=id_mu,
                parametro=parametro,
                valor=valor,
                reconhecimento=False,
            ).model_dump(mode="python")
            return {
                "ok": True,
                "payload": payload,
                "comando_medicao": deepcopy(self.comando_medicao),
                "seq": seq,
                "soe": soe_dict,
                "evento": self._evento_comando("PARAMETRO_ENVIADO", seq, soe_dict),
            }

    def apply_100_11_rx(
        self,
        payload: dict[str, Any],
        *,
        rx_iso: datetime,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        """I10: eco se reconhecimento≠true; confirmação se reconhecimento=true."""
        del lat_proc_ms, copias
        rx_iso = _parse_iso(rx_iso) or datetime.now(UTC)
        if payload.get("reconhecimento") is not True:
            return self.note_eco("100/11")

        id_mu = payload.get("idMU")
        parametro = payload.get("parametro")
        chave: tuple[int, str] | None = None
        if (
            not isinstance(id_mu, bool)
            and isinstance(id_mu, int)
            and isinstance(parametro, str)
            and parametro
        ):
            chave = (id_mu, parametro)

        pendente = self._medicao_pendentes.pop(chave, None) if chave else None
        if pendente is None:
            self.metricas["processados"] += 1
            seq = self._bump_seq()
            soe = self.add_soe(
                rx_iso=rx_iso,
                ts_src=None,
                uri="100/11",
                id_alarme=None,
                codigo_evento=None,
                area_afetada=None,
                status="PROCESSADO",
                motivo="RECONHECIMENTO_SEM_COMANDO",
                alerta_id=None,
                mensagem=(
                    f"Reconhecimento 100/11 sem comando pendente "
                    f"(idMU={id_mu!r}, parametro={parametro!r})"
                ),
                copias=1,
                lat_proc_ms=0.0,
            )
            soe_dict = soe.to_dict()
            return {
                "status": "PROCESSADO",
                "motivo": "RECONHECIMENTO_SEM_COMANDO",
                "changed": True,
                "soe": soe_dict,
                "alerta": None,
                "seq": seq,
                "alerta_id": None,
            }

        final = deepcopy(pendente)
        final["estado"] = "CONFIRMADO"
        final["resolvido_iso"] = _utc_iso(rx_iso)
        self.comando_medicao = final
        self.metricas["processados"] += 1
        self.metricas["comandos_confirmados"] += 1
        seq = self._bump_seq()
        soe = self.add_soe(
            rx_iso=rx_iso,
            ts_src=None,
            uri="100/11",
            id_alarme=None,
            codigo_evento=None,
            area_afetada=None,
            status="PROCESSADO",
            motivo="PARAMETRO_CONFIRMADO",
            alerta_id=None,
            mensagem=(
                f"Parâmetro {pendente.get('parametro')} confirmado na MU "
                f"{pendente.get('idMU')}"
            ),
            copias=1,
            lat_proc_ms=0.0,
        )
        soe_dict = soe.to_dict()
        return {
            "status": "PROCESSADO",
            "motivo": "PARAMETRO_CONFIRMADO",
            "changed": True,
            "soe": soe_dict,
            "alerta": None,
            "seq": seq,
            "alerta_id": None,
        }

    def list_atuadores(self) -> list[dict[str, Any]]:
        with self.lock:
            return [at.to_dict() for at in self.atuadores.values()]

    def check_silence_timeouts(self) -> list[dict[str, Any]]:
        """Verifica silêncio do Módulo 4 e dos atuadores (task periódica, 1 Hz).

        Toma o lock; devolve mensagens `evento` prontas para o hub.
        """
        eventos: list[dict[str, Any]] = []
        agora = datetime.now(UTC)
        with self.lock:
            f4 = self.filtragem_mod4
            if f4 is not None and not f4.get("sem_comunicacao"):
                rx = _parse_iso(f4.get("rx_iso"))
                if (
                    rx is not None
                    and (agora - rx).total_seconds() > self.settings.mod4_silencio_s
                ):
                    f4["sem_comunicacao"] = True
                    self.metricas["mod4_sem_comunicacao"] += 1
                    eventos.append(
                        self._evento_silencio("MOD4_SEM_COMUNICACAO", self._bump_seq())
                    )
            for at in self.atuadores.values():
                pendente = at.comando_pendente
                if pendente is None or pendente.get("estado") != "PENDENTE":
                    continue
                enviado = _parse_iso(pendente.get("enviado_iso"))
                if (
                    enviado is not None
                    and (agora - enviado).total_seconds()
                    > self.settings.cmd_confirm_timeout_s
                ):
                    self._encerrar_pendente(at, "SEM_CONFIRMACAO", agora)
                    self.metricas["comandos_sem_confirmacao"] += 1
                    seq = self._bump_seq()
                    soe = self.add_soe(
                        rx_iso=agora,
                        ts_src=None,
                        uri="106/1",
                        id_alarme=None,
                        codigo_evento=None,
                        area_afetada=None,
                        status="PROCESSADO",
                        motivo="COMANDO_SEM_CONFIRMACAO",
                        alerta_id=None,
                        mensagem=(
                            f"Relé {at.id_rele}: comando {pendente.get('comando')} "
                            "sem confirmação"
                        ),
                        copias=1,
                        lat_proc_ms=0.0,
                    )
                    eventos.append(
                        self._evento_silencio(
                            "COMANDO_SEM_CONFIRMACAO", seq, soe.to_dict()
                        )
                    )
            for chave, pendente_m in list(self._medicao_pendentes.items()):
                if pendente_m.get("estado") != "PENDENTE":
                    continue
                enviado_m = _parse_iso(pendente_m.get("enviado_iso"))
                if (
                    enviado_m is None
                    or (agora - enviado_m).total_seconds()
                    <= self.settings.cmd_confirm_timeout_s
                ):
                    continue
                self._medicao_pendentes.pop(chave, None)
                final_m = deepcopy(pendente_m)
                final_m["estado"] = "SEM_CONFIRMACAO"
                final_m["resolvido_iso"] = _utc_iso(agora)
                self.comando_medicao = final_m
                self.metricas["comandos_sem_confirmacao"] += 1
                seq = self._bump_seq()
                soe = self.add_soe(
                    rx_iso=agora,
                    ts_src=None,
                    uri="100/11",
                    id_alarme=None,
                    codigo_evento=None,
                    area_afetada=None,
                    status="PROCESSADO",
                    motivo="PARAMETRO_SEM_CONFIRMACAO",
                    alerta_id=None,
                    mensagem=(
                        f"Parâmetro {pendente_m.get('parametro')} na MU "
                        f"{pendente_m.get('idMU')} sem confirmação"
                    ),
                    copias=1,
                    lat_proc_ms=0.0,
                )
                eventos.append(
                    self._evento_silencio(
                        "PARAMETRO_SEM_CONFIRMACAO", seq, soe.to_dict()
                    )
                )
            for at in self.atuadores.values():
                rx_at = at.ultimo_rx_iso
                if rx_at is None or at.sem_comunicacao:
                    continue
                if rx_at.tzinfo is None:
                    rx_at = rx_at.replace(tzinfo=UTC)
                if (agora - rx_at).total_seconds() > self.settings.atuador_silencio_s:
                    # Mantém o último estado: o relé preserva a posição.
                    at.sem_comunicacao = True
                    eventos.append(
                        self._evento_silencio(
                            "ATUADOR_SEM_COMUNICACAO", self._bump_seq()
                        )
                    )
        return eventos

    def telemetria_payload_unlocked(self) -> dict[str, Any]:
        """Payload da mensagem WS `telemetria` (sem a janela completa)."""
        return {
            "medicao_por_mu": {
                chave: mu.to_dict(incluir_janela=False)
                for chave, mu in self.medicao_por_mu.items()
            },
            "filtragem_mod4": deepcopy(self.filtragem_mod4),
        }

    def apply_generic(
        self,
        *,
        uri: str,
        payload: dict[str, Any],
        rx_iso: datetime,
    ) -> dict[str, Any]:
        info = self.outros_modulos.get(uri)
        if info is None:
            info = OutroModulo()
            self.outros_modulos[uri] = info
        now = time.monotonic()
        info.count += 1
        info.ultimo_rx_iso = rx_iso
        info.ultimo_payload = deepcopy(payload)
        info._window.append(now)
        cutoff = now - 1.0
        while info._window and info._window[0] < cutoff:
            info._window.popleft()
        info.taxa_pps = float(len(info._window))
        self.metricas["processados"] += 1
        # URIs de alta frequência não geram SOE individual nem delta de alerta.
        changed = uri not in {"99/1", "99/2", "104/1"}
        seq = self.seq
        if changed:
            seq = self._bump_seq()
        return {
            "status": "PROCESSADO",
            "motivo": "GENERICO_REGISTRADO",
            "changed": changed,
            "soe": None,
            "alerta": None,
            "seq": seq,
            "alerta_id": None,
        }
