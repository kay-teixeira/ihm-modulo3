"""T29: contratos novos validam; schemas PROTECAO/ATUACAO sem campos de mapa."""

from __future__ import annotations

import json
from pathlib import Path

from app.domain.models import (
    EXPORT_MODELS,
    AlertaAtuacao,
    AlertaProtecao,
    Estado,
    WsTelemetria,
)
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = PROJECT_ROOT / "contracts" / "schemas"
EXAMPLES_DIR = PROJECT_ROOT / "contracts" / "examples"


def test_t29_export_schemas_cobre_novos() -> None:
    from scripts.export_schemas import export_schemas

    written = export_schemas()
    names = {path.name for path in written}
    assert "estado.schema.json" in names
    assert "ws_telemetria.schema.json" in names
    assert "alerta_protecao.schema.json" in names
    assert "alerta_atuacao.schema.json" in names
    for name in (
        "payload_99",
        "payload_102_1",
        "payload_104_1",
        "payload_106_2",
        "payload_106_3",
        "estado",
        "ws_telemetria",
        "alerta_protecao",
        "alerta_atuacao",
    ):
        path = SCHEMAS_DIR / f"{name}.schema.json"
        assert path.is_file(), f"schema ausente: {path}"
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        assert on_disk == EXPORT_MODELS[name].model_json_schema(mode="validation")


def test_t29_alerta_sem_campos_mapa() -> None:
    for name, model in (
        ("alerta_protecao.json", AlertaProtecao),
        ("alerta_atuacao.json", AlertaAtuacao),
    ):
        data = json.loads((EXAMPLES_DIR / name).read_text(encoding="utf-8"))
        model.model_validate(data)
        for forbidden in ("marcador", "poligono", "visivel_no_mapa"):
            bad = dict(data)
            bad[forbidden] = [[-18.9, -48.25]] if forbidden != "visivel_no_mapa" else True
            try:
                model.model_validate(bad)
                raise AssertionError(f"{name} aceitou {forbidden}")
            except ValidationError:
                pass

    schema_prot = json.loads((SCHEMAS_DIR / "alerta_protecao.schema.json").read_text(encoding="utf-8"))
    schema_atu = json.loads((SCHEMAS_DIR / "alerta_atuacao.schema.json").read_text(encoding="utf-8"))
    for schema in (schema_prot, schema_atu):
        props = schema.get("properties", {})
        for forbidden in ("marcador", "poligono", "visivel_no_mapa"):
            assert forbidden not in props


def test_t29_estado_e_telemetria() -> None:
    estado = json.loads((EXAMPLES_DIR / "estado.json").read_text(encoding="utf-8"))
    Estado.model_validate(estado)
    WsTelemetria.model_validate(
        {
            "type": "telemetria",
            "server_ts_ms": 1.0,
            "medicao_por_mu": {},
            "filtragem_mod4": None,
        }
    )
