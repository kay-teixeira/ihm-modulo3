"""Parser/validação UDP na ordem da seção 5.4."""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import ValidationError

from app.config import Settings, get_settings
from app.domain.models import (
    Payload99,
    Payload102_1,
    Payload104_1,
    Payload105_1,
    Payload105_2,
    Payload106_2,
    Payload106_3,
)
from app.pipeline.types import URI_CATALOG, ParseResult

logger = logging.getLogger(__name__)

_PAYLOAD_MODELS = {
    "99/1": Payload99,
    "99/2": Payload99,
    "102/1": Payload102_1,
    "104/1": Payload104_1,
    "106/2": Payload106_2,
    "106/3": Payload106_3,
}


def _reject_constant(name: str) -> None:
    raise ValueError(f"constante JSON não permitida: {name}")


def _find_uri_key(obj: dict[str, Any]) -> Any:
    for key, value in obj.items():
        if isinstance(key, str) and key.lower() == "uri":
            return value
    return None


def _map_validation_error(exc: ValidationError, uri: str) -> str:
    for err in exc.errors():
        loc = err.get("loc", ())
        msg = str(err.get("msg", ""))
        ctx = err.get("ctx") or {}
        err_type = err.get("type", "")

        # ValueError customizados propagam o motivo no ctx/error.
        for candidate in (ctx.get("error"), msg):
            text = str(candidate)
            for motivo in (
                "TIMESTAMP_INVALIDO",
                "POLIGONO_INVALIDO",
                "STRING_INVALIDA",
                "ID_ALARME_INVALIDO",
                "CODIGO_EVENTO_NAO_SUPORTADO",
                "TIPO_INVALIDO",
                "CAMPO_AUSENTE",
            ):
                if motivo in text:
                    return motivo

        field = loc[0] if loc else None
        if err_type == "missing":
            return "CAMPO_AUSENTE"
        if field == "id_alarme":
            if err_type in {"greater_than_equal", "less_than_equal"}:
                return "ID_ALARME_INVALIDO"
            return "TIPO_INVALIDO"
        if field == "codigo_evento":
            return "CODIGO_EVENTO_NAO_SUPORTADO"
        if field in {"timestamp", "timpeStamping"}:
            return "TIMESTAMP_INVALIDO"
        if field in {
            "causa_raiz",
            "area_afetada",
            "idAtivo",
            "tipo_falha",
            "status_evento",
            "variavelDescrepante",
            "parametro",
        }:
            return "STRING_INVALIDA"
        if field == "poligono":
            return "POLIGONO_INVALIDO"
        if field in {
            "qtd_pacotes_associados",
            "id_consumidor",
            "frequencia_quedas",
            "idMU",
            "id_rele",
            "medidas",
            "eventos_por_mu",
            "eventos_total",
            "fase",
        }:
            return "TIPO_INVALIDO"
        if "literal_error" in err_type and field == "URI":
            return "URI_DESCONHECIDA"
        if "literal_error" in err_type and field == "codigo_evento":
            return "CODIGO_EVENTO_NAO_SUPORTADO"
        if "literal_error" in err_type and field in {
            "fase",
            "faseDescrepante",
            "estado_atual",
            "estado_comandado",
            "comando",
        }:
            return "TIPO_INVALIDO"
    return "TIPO_INVALIDO"


def _canonical_json(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def parse_datagram(
    data: bytes,
    *,
    src_ip: str | None = None,
    settings: Settings | None = None,
) -> ParseResult:
    cfg = settings or get_settings()

    if cfg.allowed_sources and src_ip is not None and src_ip not in cfg.allowed_sources:
        return ParseResult(ok=False, motivo="ORIGEM_NAO_PERMITIDA")

    if not data:
        return ParseResult(ok=False, motivo="DATAGRAMA_VAZIO")

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return ParseResult(ok=False, motivo="ENCODING_INVALIDO")

    try:
        loaded = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, json.JSONDecodeError):
        return ParseResult(ok=False, motivo="JSON_INVALIDO")

    if not isinstance(loaded, dict):
        return ParseResult(ok=False, motivo="RAIZ_NAO_OBJETO")

    uri_raw = _find_uri_key(loaded)
    if uri_raw is None:
        return ParseResult(ok=False, motivo="URI_AUSENTE", raw_obj=loaded)
    if not isinstance(uri_raw, str):
        return ParseResult(ok=False, motivo="URI_AUSENTE", raw_obj=loaded)

    uri = uri_raw.strip()
    if uri not in URI_CATALOG:
        return ParseResult(ok=False, motivo="URI_DESCONHECIDA", uri=uri, raw_obj=loaded)

    # Normaliza chave URI canônica no objeto para validação.
    normalized = dict(loaded)
    for key in list(normalized.keys()):
        if isinstance(key, str) and key.lower() == "uri" and key != "URI":
            normalized.pop(key)
    normalized["URI"] = uri

    try:
        if uri == "105/1":
            # Ajusta max polígono conforme config.
            payload = Payload105_1.model_validate(normalized)
            if payload.poligono is not None and len(payload.poligono) > cfg.max_poligono_vertices:
                return ParseResult(
                    ok=False,
                    motivo="POLIGONO_INVALIDO",
                    uri=uri,
                    raw_obj=normalized,
                )
            if payload.regra_disparada != "REGRA_1_VOLUME":
                logger.warning(
                    "REGRA_INESPERADA uri=%s regra=%s",
                    uri,
                    payload.regra_disparada,
                )
            return ParseResult(
                ok=True,
                uri=uri,
                payload=payload,
                raw_obj=normalized,
                canonical_json=_canonical_json(normalized),
            )
        if uri == "105/2":
            payload_105_2 = Payload105_2.model_validate(normalized)
            if payload_105_2.regra_disparada != "REGRA_2_OSCILACAO":
                logger.warning(
                    "REGRA_INESPERADA uri=%s regra=%s",
                    uri,
                    payload_105_2.regra_disparada,
                )
            return ParseResult(
                ok=True,
                uri=uri,
                payload=payload_105_2,
                raw_obj=normalized,
                canonical_json=_canonical_json(normalized),
            )
        model_cls = _PAYLOAD_MODELS.get(uri)
        if model_cls is not None:
            typed_payload = model_cls.model_validate(normalized)  # type: ignore[attr-defined]
            return ParseResult(
                ok=True,
                uri=uri,
                payload=typed_payload,
                raw_obj=normalized,
                canonical_json=_canonical_json(normalized),
            )
        # Genérico: objeto JSON com URI conhecida (100/11, 106/1).
        return ParseResult(
            ok=True,
            uri=uri,
            payload=normalized,
            raw_obj=normalized,
            canonical_json=_canonical_json(normalized),
        )
    except ValidationError as exc:
        return ParseResult(
            ok=False,
            motivo=_map_validation_error(exc, uri),
            uri=uri,
            raw_obj=normalized,
        )
    except Exception:
        logger.exception("ERRO_INTERNO no parser uri=%s", uri)
        return ParseResult(ok=False, motivo="ERRO_INTERNO", uri=uri, raw_obj=normalized)
