"""T22: 102/1 — alerta PROTECAO, ack, FIM órfão, SOE."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from app.config import Settings
from app.domain.state import StateStore
from app.pipeline.dedup import DedupStore
from app.pipeline.processor import PipelineProcessor

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = PROJECT_ROOT / "contracts" / "examples"


def _load(name: str) -> dict:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def _proc(**settings_kw: object) -> PipelineProcessor:
    settings = Settings(**settings_kw)  # type: ignore[arg-type]
    store = StateStore(settings)
    dedup = DedupStore(settings)
    return PipelineProcessor(store=store, settings=settings, dedup=dedup)


def test_t22_inicio_fim_repeticoes_ack() -> None:
    proc = _proc()
    inicio = _load("102_1_protecao.json")
    out = proc.process_json_obj(inicio)
    assert out.status == "PROCESSADO"
    assert out.changed is True
    assert out.alerta is not None
    assert out.alerta["estado"] == "ATIVO"
    assert out.alerta["alerta_id"] == "PROT-1"
    assert out.motivo == "PROTECAO_INICIO"
    for forbidden in ("marcador", "poligono", "visivel_no_mapa"):
        assert forbidden not in out.alerta

    out2 = proc.process_json_obj(inicio)
    assert out2.alerta is not None
    assert out2.alerta["repeticoes"] == 2

    fim = copy.deepcopy(inicio)
    fim["status_evento"] = "FIM"
    out3 = proc.process_json_obj(fim)
    assert out3.alerta is not None
    assert out3.alerta["estado"] == "NORMALIZADO"
    assert out3.motivo == "PROTECAO_FIM"

    ack = proc.store.acknowledge("PROT-1")
    assert ack is not None
    assert ack["reconhecido"] is True


def test_t22_fim_orfao_sem_fantasma() -> None:
    proc = _proc()
    fim = _load("102_1_protecao.json")
    fim["status_evento"] = "FIM"
    fim["idMU"] = 9
    out = proc.process_json_obj(fim)
    assert out.status == "PROCESSADO"
    assert out.motivo == "PROTECAO_FIM_SEM_INICIO"
    assert out.alerta is None
    snap = proc.store.snapshot()
    assert not any(a["alerta_id"] == "PROT-9" for a in snap["alertas"])
    soe = [s for s in snap["soe"] if s["motivo"] == "PROTECAO_FIM_SEM_INICIO"]
    assert len(soe) == 1
