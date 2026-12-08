"""Modelos Pydantic v2 — contratos UDP, alertas, SOE, Estado e WebSocket."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)

MAX_POLIGONO_VERTICES_DEFAULT = 1000
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")

LatLon = Annotated[list[StrictFloat | StrictInt], Field(min_length=2, max_length=2)]


def _has_control_chars(value: str) -> bool:
    return _CTRL_RE.search(value) is not None


def _parse_iso_utc(value: str) -> datetime:
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError("TIMESTAMP_INVALIDO") from exc
    if dt.tzinfo is None:
        raise ValueError("TIMESTAMP_INVALIDO")
    return dt.astimezone(UTC)


def _normalize_poligono(
    vertices: list[list[float]] | None,
    *,
    required: bool,
    max_vertices: int = MAX_POLIGONO_VERTICES_DEFAULT,
) -> list[list[float]] | None:
    if vertices is None:
        if required:
            raise ValueError("POLIGONO_INVALIDO")
        return None
    if not isinstance(vertices, list):
        # Pydantic v2 só converte ValueError em erro de validação (não TypeError).
        raise ValueError("POLIGONO_INVALIDO")  # noqa: TRY004
    cleaned: list[list[float]] = []
    for vertex in vertices:
        if not isinstance(vertex, (list, tuple)) or len(vertex) != 2:
            raise ValueError("POLIGONO_INVALIDO")  # noqa: TRY004
        try:
            lat = float(vertex[0])
            lon = float(vertex[1])
        except (TypeError, ValueError) as exc:
            raise ValueError("POLIGONO_INVALIDO") from exc
        if not math.isfinite(lat) or not math.isfinite(lon):
            raise ValueError("POLIGONO_INVALIDO")
        if lat < -90 or lat > 90 or lon < -180 or lon > 180:
            raise ValueError("POLIGONO_INVALIDO")
        cleaned.append([lat, lon])
    if cleaned and cleaned[0] == cleaned[-1] and len(cleaned) > 1:
        cleaned = cleaned[:-1]
    if len(cleaned) < 3 or len(cleaned) > max_vertices:
        raise ValueError("POLIGONO_INVALIDO")
    return cleaned


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class Payload105_1(StrictModel):
    """Payload UDP 105/1 — evento regional."""

    URI: Literal["105/1"]
    id_alarme: Annotated[StrictInt, Field(ge=1)]
    timestamp: datetime
    codigo_evento: Literal[0, 1]
    causa_raiz: Annotated[StrictStr, Field(max_length=128)]
    regra_disparada: StrictStr
    area_afetada: Annotated[StrictStr, Field(max_length=64)]
    qtd_pacotes_associados: Annotated[StrictInt, Field(ge=0)]
    poligono: list[LatLon] | None = None

    @field_validator("timestamp", mode="before")
    @classmethod
    def _timestamp_utc(cls, value: Any) -> datetime:
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise ValueError("TIMESTAMP_INVALIDO")
            return value.astimezone(UTC)
        if isinstance(value, str):
            return _parse_iso_utc(value)
        raise ValueError("TIMESTAMP_INVALIDO")

    @field_validator("causa_raiz")
    @classmethod
    def _causa_raiz_ok(cls, value: str) -> str:
        if _has_control_chars(value):
            raise ValueError("STRING_INVALIDA")
        return value

    @field_validator("area_afetada")
    @classmethod
    def _area_ok(cls, value: str) -> str:
        if _has_control_chars(value):
            raise ValueError("STRING_INVALIDA")
        return value.strip().upper()

    @model_validator(mode="after")
    def _poligono_por_codigo(self) -> Payload105_1:
        required = self.codigo_evento == 1
        self.poligono = _normalize_poligono(self.poligono, required=required)
        return self


class Payload105_2(StrictModel):
    """Payload UDP 105/2 — oscilação pontual."""

    URI: Literal["105/2"]
    id_alarme: Annotated[StrictInt, Field(ge=1)]
    timestamp: datetime
    codigo_evento: Literal[3]
    causa_raiz: Annotated[StrictStr, Field(max_length=128)]
    regra_disparada: StrictStr
    id_consumidor: Annotated[StrictInt, Field(ge=1)]
    frequencia_quedas: Annotated[StrictInt, Field(ge=1)]

    @field_validator("timestamp", mode="before")
    @classmethod
    def _timestamp_utc(cls, value: Any) -> datetime:
        if isinstance(value, datetime):
            if value.tzinfo is None:
                raise ValueError("TIMESTAMP_INVALIDO")
            return value.astimezone(UTC)
        if isinstance(value, str):
            return _parse_iso_utc(value)
        raise ValueError("TIMESTAMP_INVALIDO")

    @field_validator("causa_raiz")
    @classmethod
    def _causa_raiz_ok(cls, value: str) -> str:
        if _has_control_chars(value):
            raise ValueError("STRING_INVALIDA")
        return value


def _dt_optional(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("TIMESTAMP_INVALIDO")
        return value.astimezone(UTC)
    if isinstance(value, str):
        return _parse_iso_utc(value)
    raise ValueError("TIMESTAMP_INVALIDO")


def _dt_required(value: Any) -> datetime:
    result = _dt_optional(value)
    if result is None:
        raise ValueError("TIMESTAMP_INVALIDO")
    return result


def _finite_number(value: Any) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("TIPO_INVALIDO")  # noqa: TRY004
    if not math.isfinite(float(value)):
        raise ValueError("TIPO_INVALIDO")
    return value


def _net_str(value: str, *, max_len: int = 64) -> str:
    if _has_control_chars(value):
        raise ValueError("STRING_INVALIDA")
    if len(value) > max_len:
        raise ValueError("STRING_INVALIDA")
    return value


class MedidaFase(StrictModel):
    fase: Literal["A", "B", "C", "N"]
    tensao: StrictFloat | StrictInt
    corrente: StrictFloat | StrictInt
    angTensao: StrictFloat | StrictInt
    potApaVA: StrictFloat | StrictInt
    potReatVAr: StrictFloat | StrictInt
    potRealW: StrictFloat | StrictInt
    fatorP: StrictFloat | StrictInt
    freq: StrictFloat | StrictInt

    @field_validator(
        "tensao",
        "corrente",
        "angTensao",
        "potApaVA",
        "potReatVAr",
        "potRealW",
        "fatorP",
        "freq",
        mode="before",
    )
    @classmethod
    def _nums_finite(cls, value: Any) -> float | int:
        return _finite_number(value)


class Payload99(StrictModel):
    """Payload UDP 99/1 e 99/2 — medição (Módulo 1)."""

    URI: Literal["99/1", "99/2"]
    idMU: Annotated[StrictInt, Field(ge=1)]
    idAtivo: Annotated[StrictStr, Field(max_length=64)]
    numPct: StrictInt
    timpeStamping: datetime | None = None
    timestamp: datetime | None = None
    freqEnvioMS: StrictInt
    medidas: list[MedidaFase]
    variavelDescrepante: Annotated[StrictStr, Field(max_length=64)] | None = None
    faseDescrepante: Literal["A", "B", "C", "N"] | None = None

    @field_validator("timpeStamping", "timestamp", mode="before")
    @classmethod
    def _ts_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)

    @field_validator("idAtivo")
    @classmethod
    def _id_ativo_ok(cls, value: str) -> str:
        return _net_str(value)

    @field_validator("variavelDescrepante")
    @classmethod
    def _var_ok(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _net_str(value)

    @field_validator("medidas", mode="before")
    @classmethod
    def _medidas_lista(cls, value: Any) -> Any:
        if not isinstance(value, list):
            raise ValueError("TIPO_INVALIDO")  # noqa: TRY004
        return value

    @model_validator(mode="after")
    def _ts_e_99_2(self) -> Payload99:
        if self.timpeStamping is None and self.timestamp is None:
            raise ValueError("CAMPO_AUSENTE")
        if self.URI == "99/2" and (
            self.variavelDescrepante is None or self.faseDescrepante is None
        ):
            raise ValueError("CAMPO_AUSENTE")
        return self

    @property
    def ts_src(self) -> datetime:
        ts = self.timpeStamping if self.timpeStamping is not None else self.timestamp
        assert ts is not None
        return ts


class Payload102_1(StrictModel):
    """Payload UDP 102/1 — proteção (Módulo 2)."""

    URI: Literal["102/1"]
    idMU: Annotated[StrictInt, Field(ge=1)]
    tipo_falha: Annotated[StrictStr, Field(max_length=64)]
    status_evento: Annotated[StrictStr, Field(max_length=64)]
    timestamp: datetime

    @field_validator("timestamp", mode="before")
    @classmethod
    def _ts(cls, value: Any) -> datetime:
        return _dt_required(value)

    @field_validator("tipo_falha", "status_evento")
    @classmethod
    def _str_ok(cls, value: str) -> str:
        return _net_str(value)


class EventoPorMU(StrictModel):
    idMU: Annotated[StrictInt, Field(ge=1)]
    qtd: Annotated[StrictInt, Field(ge=0)]


class Payload104_1(StrictModel):
    """Payload UDP 104/1 — filtragem (Módulo 4)."""

    URI: Literal["104/1"]
    eventos_total: Annotated[StrictInt, Field(ge=0)]
    eventos_por_mu: list[EventoPorMU]
    timestamp: datetime

    @field_validator("timestamp", mode="before")
    @classmethod
    def _ts(cls, value: Any) -> datetime:
        return _dt_required(value)

    @field_validator("eventos_por_mu", mode="before")
    @classmethod
    def _lista(cls, value: Any) -> Any:
        if not isinstance(value, list):
            raise ValueError("TIPO_INVALIDO")  # noqa: TRY004
        return value


class Payload106_2(StrictModel):
    """Payload UDP 106/2 — estado do atuador (Módulo 6)."""

    URI: Literal["106/2"]
    id_rele: Annotated[StrictInt, Field(ge=1)]
    estado_atual: Literal["ABERTO", "FECHADO"]


class Payload106_3(StrictModel):
    """Payload UDP 106/3 — falha de atuação (Módulo 6)."""

    URI: Literal["106/3"]
    id_rele: Annotated[StrictInt, Field(ge=1)]
    estado_comandado: Literal["ABERTO", "FECHADO"]
    estado_atual: Literal["ABERTO", "FECHADO"]


class AlertaRegional(StrictModel):
    alerta_id: StrictStr
    tipo: Literal["REGIONAL"]
    uri: Literal["105/1"]
    estado: Literal["ATIVO", "NORMALIZADO"]
    reconhecido: StrictBool
    area_afetada: StrictStr
    fora_de_foco: StrictBool
    visivel_no_mapa: StrictBool
    causa_raiz: StrictStr
    regra_disparada: StrictStr
    qtd_consumidores_abertura: StrictInt
    qtd_consumidores_restabelecimento: StrictInt | None
    poligono: list[LatLon] | None
    poligono_ultimo: list[LatLon] | None
    marcador: LatLon | None
    id_alarme_abertura: StrictInt
    id_alarme_restabelecimento: StrictInt | None
    ts_abertura_src: datetime
    ts_restabelecimento_src: datetime | None
    duracao_s: StrictFloat | StrictInt | None
    rx_abertura_iso: datetime
    atualizacoes: StrictInt

    @field_validator(
        "ts_abertura_src",
        "ts_restabelecimento_src",
        "rx_abertura_iso",
        mode="before",
    )
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class AlertaOscilacao(StrictModel):
    """Alerta 105/2 — sem campos de mapa (D5)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    alerta_id: StrictStr
    tipo: Literal["OSCILACAO"]
    uri: Literal["105/2"]
    estado: Literal["ATIVO"]
    reconhecido: StrictBool
    id_consumidor: StrictInt
    area_afetada: StrictStr | None
    fora_de_foco: StrictBool
    causa_raiz: StrictStr
    regra_disparada: StrictStr
    frequencia_quedas: StrictInt
    ocorrencias: StrictInt
    ultimo_id_alarme: StrictInt
    ts_src: datetime
    rx_iso: datetime

    @field_validator("ts_src", "rx_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime:
        return _dt_required(value)


class AlertaProtecao(StrictModel):
    """Alerta 102/1 — sem campos de mapa."""

    model_config = ConfigDict(extra="forbid", strict=True)

    alerta_id: StrictStr
    tipo: Literal["PROTECAO"]
    uri: Literal["102/1"]
    estado: Literal["ATIVO", "NORMALIZADO"]
    reconhecido: StrictBool
    idMU: StrictInt
    tipo_falha: StrictStr
    status_evento: StrictStr
    repeticoes: StrictInt
    ts_inicio_src: datetime | None
    ts_fim_src: datetime | None
    rx_inicio_iso: datetime | None
    rx_fim_iso: datetime | None

    @field_validator(
        "ts_inicio_src",
        "ts_fim_src",
        "rx_inicio_iso",
        "rx_fim_iso",
        mode="before",
    )
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class AlertaAtuacao(StrictModel):
    """Alerta 106/3 — falha de atuação, sem campos de mapa."""

    model_config = ConfigDict(extra="forbid", strict=True)

    alerta_id: StrictStr
    tipo: Literal["ATUACAO"]
    uri: Literal["106/3"]
    estado: Literal["ATIVO", "NORMALIZADO"]
    reconhecido: StrictBool
    id_rele: StrictInt
    estado_comandado: StrictStr
    estado_atual: StrictStr
    ts_src: datetime | None
    rx_iso: datetime

    @field_validator("ts_src", "rx_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class MedicaoFaseLeitura(StrictModel):
    corrente: StrictFloat | StrictInt
    tensao: StrictFloat | StrictInt


class MedicaoAlteracao(StrictModel):
    variavelDescrepante: StrictStr
    faseDescrepante: StrictStr
    ts_src: datetime | None = None

    @field_validator("ts_src", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class MedicaoUltimo(StrictModel):
    ts_src: datetime
    model_config = ConfigDict(extra="allow", strict=True)

    @field_validator("ts_src", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime:
        return _dt_required(value)


class MedicaoMU(StrictModel):
    idMU: StrictInt
    idAtivo: StrictStr
    ultimo_rx_iso: datetime
    pacotes: StrictInt
    ultimo: dict[str, Any]
    janela: list[dict[str, Any]]
    alteracao: MedicaoAlteracao | None = None

    @field_validator("ultimo_rx_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime:
        return _dt_required(value)


class FiltragemMod4(StrictModel):
    eventos_total: StrictInt
    eventos_por_mu: list[EventoPorMU]
    timestamp: datetime | None
    rx_iso: datetime | None
    sem_comunicacao: StrictBool

    @field_validator("timestamp", "rx_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class ComandoAtuadorInfo(StrictModel):
    comando: Literal["ABRIR", "FECHAR"]
    enviado_iso: datetime
    estado: Literal["PENDENTE", "CONFIRMADO", "SEM_CONFIRMACAO", "FALHA_ATUACAO"]

    @field_validator("enviado_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime:
        return _dt_required(value)


class AtuadorEstado(StrictModel):
    id_rele: StrictInt
    idMU: StrictInt | None
    estado_atual: Literal["ABERTO", "FECHADO"] | None
    estado_comandado: Literal["ABERTO", "FECHADO"] | None
    falha_atuacao: StrictBool
    ultimo_rx_iso: datetime | None
    sem_comunicacao: StrictBool
    comando_pendente: ComandoAtuadorInfo | None = None
    ultimo_comando: ComandoAtuadorInfo | None = None

    @field_validator("ultimo_rx_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class ComandoAtuadorReq(StrictModel):
    """Corpo REST POST /api/comandos/atuador."""

    id_rele: Annotated[StrictInt, Field(ge=1)]
    comando: Literal["ABRIR", "FECHAR"]


class ComandoMedicaoRequest(StrictModel):
    """Corpo REST POST /api/comandos/medicao — só idMU, parametro e valor.

    Campos extras (ex.: reconhecimento) são ignorados; o backend monta
    Payload100_11 com reconhecimento=False no pacote UDP.
    """

    model_config = ConfigDict(extra="ignore", strict=True)

    idMU: Annotated[StrictInt, Field(ge=1)]
    parametro: Annotated[StrictStr, Field(min_length=1, max_length=64)]
    valor: StrictFloat | StrictInt

    @field_validator("valor", mode="before")
    @classmethod
    def _valor_ok(cls, value: Any) -> float | int:
        return _finite_number(value)

    @field_validator("parametro")
    @classmethod
    def _param_ok(cls, value: str) -> str:
        return _net_str(value)


# Alias histórico (mesmo contrato REST de 3 campos).
ComandoMedicao = ComandoMedicaoRequest


class Payload100_11(StrictModel):
    """Pacote UDP 100/11 (formato confirmado pelo Módulo 1)."""

    URI: Literal["100/11"]
    idMU: Annotated[StrictInt, Field(ge=1)]
    parametro: Annotated[StrictStr, Field(min_length=1, max_length=64)]
    valor: StrictFloat | StrictInt
    reconhecimento: StrictBool

    @field_validator("valor", mode="before")
    @classmethod
    def _valor_ok(cls, value: Any) -> float | int:
        return _finite_number(value)

    @field_validator("parametro")
    @classmethod
    def _param_ok(cls, value: str) -> str:
        return _net_str(value)


class ComandoMedicaoInfo(StrictModel):
    """Último comando 100/11 (pendente / confirmado / sem confirmação)."""

    idMU: StrictInt
    parametro: StrictStr
    valor: StrictFloat | StrictInt
    enviado_iso: datetime
    estado: Literal["PENDENTE", "CONFIRMADO", "SEM_CONFIRMACAO", "SUBSTITUIDO"]
    resolvido_iso: datetime | None = None

    @field_validator("enviado_iso", "resolvido_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)

    @field_validator("valor", mode="before")
    @classmethod
    def _valor_ok(cls, value: Any) -> float | int:
        return _finite_number(value)


class SoeEntry(StrictModel):
    soe_id: StrictInt
    rx_iso: datetime
    ts_src: datetime | None
    uri: StrictStr
    id_alarme: StrictInt | None
    codigo_evento: StrictInt | None
    area_afetada: StrictStr | None
    status: StrictStr
    motivo: StrictStr
    alerta_id: StrictStr | None
    mensagem: StrictStr
    copias: StrictInt
    lat_proc_ms: StrictFloat | StrictInt

    @field_validator("rx_iso", "ts_src", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


class EstadoConfig(StrictModel):
    zona_foco: StrictStr
    centro: LatLon
    zoom: StrictInt
    politica_outras_zonas: Literal["log_only", "show_all", "ignore"]
    deadline_alarme_ms: StrictInt


class OutroModuloInfo(StrictModel):
    count: StrictInt
    taxa_pps: StrictFloat | StrictInt
    ultimo_rx_iso: datetime | None
    ultimo_payload: dict[str, Any] | str | None

    @field_validator("ultimo_rx_iso", mode="before")
    @classmethod
    def _dt_fields(cls, value: Any) -> datetime | None:
        return _dt_optional(value)


AlertaAny = AlertaRegional | AlertaOscilacao | AlertaProtecao | AlertaAtuacao


class Estado(StrictModel):
    seq: StrictInt
    config: EstadoConfig
    alertas: list[AlertaAny]
    soe: list[SoeEntry]
    outros_modulos: dict[str, OutroModuloInfo]
    medicao_por_mu: dict[str, MedicaoMU] = Field(default_factory=dict)
    filtragem_mod4: FiltragemMod4 | None = None
    atuadores: dict[str, AtuadorEstado] = Field(default_factory=dict)
    comando_medicao: ComandoMedicaoInfo | None = None
    metricas: dict[str, Any]


class WsSnapshot(StrictModel):
    type: Literal["snapshot"]
    seq: StrictInt
    server_ts_ms: StrictFloat | StrictInt
    estado: Estado


class WsEvento(StrictModel):
    type: Literal["evento"]
    seq: StrictInt
    server_ts_ms: StrictFloat | StrictInt
    t_rx_server_ms: StrictFloat | StrictInt | None = None
    lat_proc_ms: StrictFloat | StrictInt | None = None
    acao: StrictStr
    alerta: AlertaAny | None
    soe: SoeEntry | None


class WsMetricas(StrictModel):
    type: Literal["metricas"]
    server_ts_ms: StrictFloat | StrictInt
    metricas: dict[str, Any]


class WsTelemetria(StrictModel):
    type: Literal["telemetria"]
    server_ts_ms: StrictFloat | StrictInt
    medicao_por_mu: dict[str, Any]
    filtragem_mod4: FiltragemMod4 | dict[str, Any] | None


class WsHb(StrictModel):
    type: Literal["hb"]
    seq: StrictInt
    server_ts_ms: StrictFloat | StrictInt


class WsPing(StrictModel):
    type: Literal["ping"]
    t0: StrictFloat | StrictInt


class WsPong(StrictModel):
    type: Literal["pong"]
    t0: StrictFloat | StrictInt
    server_ts_ms: StrictFloat | StrictInt


class WsLatReport(StrictModel):
    type: Literal["lat_report"]
    seq: StrictInt
    alerta_id: StrictStr
    lat_ui_ms: StrictFloat | StrictInt
    lat_e2e_ms: StrictFloat | StrictInt


# Modelos exportados para contracts/schemas (nome de arquivo = chave).
EXPORT_MODELS: dict[str, type[BaseModel]] = {
    "payload_99": Payload99,
    "payload_102_1": Payload102_1,
    "payload_104_1": Payload104_1,
    "payload_105_1": Payload105_1,
    "payload_105_2": Payload105_2,
    "payload_100_11": Payload100_11,
    "payload_106_2": Payload106_2,
    "payload_106_3": Payload106_3,
    "alerta_regional": AlertaRegional,
    "alerta_oscilacao": AlertaOscilacao,
    "alerta_protecao": AlertaProtecao,
    "alerta_atuacao": AlertaAtuacao,
    "medicao_mu": MedicaoMU,
    "filtragem_mod4": FiltragemMod4,
    "atuador_estado": AtuadorEstado,
    "soe_entry": SoeEntry,
    "estado": Estado,
    "ws_snapshot": WsSnapshot,
    "ws_evento": WsEvento,
    "ws_metricas": WsMetricas,
    "ws_telemetria": WsTelemetria,
    "ws_hb": WsHb,
    "ws_ping": WsPing,
    "ws_pong": WsPong,
    "ws_lat_report": WsLatReport,
}

# Mapeamento example JSON → modelo (etapa 1 / T20 parcial).
EXAMPLE_MODEL_MAP: dict[str, type[BaseModel]] = {
    "99_1_medicao.json": Payload99,
    "99_2_descrepante.json": Payload99,
    "100_11_comando.json": Payload100_11,
    "102_1_protecao.json": Payload102_1,
    "104_1_filtragem.json": Payload104_1,
    "105_1_abertura.json": Payload105_1,
    "105_1_restabelecimento.json": Payload105_1,
    "105_2_oscilacao.json": Payload105_2,
    "106_2_estado.json": Payload106_2,
    "106_3_falha.json": Payload106_3,
    "alerta_regional.json": AlertaRegional,
    "alerta_oscilacao.json": AlertaOscilacao,
    "alerta_protecao.json": AlertaProtecao,
    "alerta_atuacao.json": AlertaAtuacao,
    "soe_entry.json": SoeEntry,
    "estado.json": Estado,
    "ws_snapshot.json": WsSnapshot,
    "ws_evento.json": WsEvento,
}