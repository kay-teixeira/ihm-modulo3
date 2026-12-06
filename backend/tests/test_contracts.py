"""T20 (parcial etapa 1): examples validam nos modelos; schemas exportados batem."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.domain.models import (
    EXAMPLE_MODEL_MAP,
    EXPORT_MODELS,
    AlertaAtuacao,
    AlertaOscilacao,
    AlertaProtecao,
    Payload105_1,
    Payload105_2,
)
from pydantic import BaseModel, ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES_DIR = PROJECT_ROOT / "contracts" / "examples"
SCHEMAS_DIR = PROJECT_ROOT / "contracts" / "schemas"
ZONAS_PATH = PROJECT_ROOT / "backend" / "config" / "zonas.json"


def _load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_examples_exist_and_are_mapped() -> None:
    files = sorted(EXAMPLES_DIR.glob("*.json"))
    assert files, "contracts/examples/ está vazio"
    names = {p.name for p in files}
    assert names == set(EXAMPLE_MODEL_MAP.keys()), (
        f"Examples sem mapeamento ou sobrando: "
        f"files={names} map={set(EXAMPLE_MODEL_MAP.keys())}"
    )


@pytest.mark.parametrize("filename,model", sorted(EXAMPLE_MODEL_MAP.items()))
def test_example_validates_against_model(filename: str, model: type[BaseModel]) -> None:
    path = EXAMPLES_DIR / filename
    payload = _load_json(path)
    instance = model.model_validate(payload)
    assert instance is not None


def test_udp_section5_payloads_exact_fields() -> None:
    abertura = Payload105_1.model_validate(_load_json(EXAMPLES_DIR / "105_1_abertura.json"))
    assert abertura.URI == "105/1"
    assert abertura.codigo_evento == 1
    assert abertura.id_alarme == 1
    assert abertura.area_afetada == "ZONA_LESTE"
    assert abertura.poligono is not None
    assert len(abertura.poligono) == 4

    restab = Payload105_1.model_validate(
        _load_json(EXAMPLES_DIR / "105_1_restabelecimento.json")
    )
    assert restab.codigo_evento == 0
    assert restab.id_alarme == 2

    osc = Payload105_2.model_validate(_load_json(EXAMPLES_DIR / "105_2_oscilacao.json"))
    assert osc.URI == "105/2"
    assert osc.codigo_evento == 3
    assert osc.id_consumidor == 123456


def test_alerta_oscilacao_rejects_map_fields() -> None:
    data = _load_json(EXAMPLES_DIR / "alerta_oscilacao.json")
    assert isinstance(data, dict)
    for forbidden in ("marcador", "poligono", "visivel_no_mapa"):
        bad = dict(data)
        bad[forbidden] = [[-18.9, -48.25]] if forbidden != "visivel_no_mapa" else True
        with pytest.raises(ValidationError):
            AlertaOscilacao.model_validate(bad)


@pytest.mark.parametrize(
    "filename,model",
    [
        ("alerta_protecao.json", AlertaProtecao),
        ("alerta_atuacao.json", AlertaAtuacao),
    ],
)
def test_alerta_integracao_rejects_map_fields(
    filename: str, model: type[BaseModel]
) -> None:
    data = _load_json(EXAMPLES_DIR / filename)
    assert isinstance(data, dict)
    for forbidden in ("marcador", "poligono", "visivel_no_mapa"):
        bad = dict(data)
        bad[forbidden] = [[-18.9, -48.25]] if forbidden != "visivel_no_mapa" else True
        with pytest.raises(ValidationError):
            model.model_validate(bad)


def test_exported_schemas_match_models() -> None:
    # Garante que export_schemas já foi executado (ou regenera inline).
    from scripts.export_schemas import export_schemas

    written = export_schemas()
    assert written
    for name, model in EXPORT_MODELS.items():
        path = SCHEMAS_DIR / f"{name}.schema.json"
        assert path.is_file(), f"schema ausente: {path}"
        on_disk = _load_json(path)
        expected = model.model_json_schema(mode="validation")
        assert on_disk == expected, f"schema divergente: {name}"


def test_zonas_json_table_2_2() -> None:
    zonas = _load_json(ZONAS_PATH)
    assert isinstance(zonas, list)
    assert len(zonas) == 6
    codigos = [z["codigo"] for z in zonas]
    assert codigos == [
        "ZONA_CENTRO",
        "ZONA_SUDOESTE",
        "ZONA_LESTE",
        "ZONA_NORTE",
        "ZONA_SUL",
        "ZONA_OESTE",
    ]
    leste = next(z for z in zonas if z["codigo"] == "ZONA_LESTE")
    assert leste["lat"] == -18.905
    assert leste["lon"] == -48.25
    assert leste["id_ini"] == 100001
    assert leste["id_fim"] == 150000
