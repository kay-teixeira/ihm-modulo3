"""T21: 99/1 e 99/2 — medição, janela, formatos inválidos, sem SOE por pacote."""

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


def test_t21_99_1_timpestamping_e_janela() -> None:
    proc = _proc(med_janela=50)
    base = _load("99_1_medicao.json")
    for i in range(55):
        p = copy.deepcopy(base)
        p["numPct"] = 1500 + i
        p["medidas"][0]["corrente"] = 10.0 + i
        out = proc.process_json_obj(p)
        assert out.status == "PROCESSADO"
        assert out.changed is False

    snap = proc.store.snapshot()
    mu = snap["medicao_por_mu"]["3"]
    assert mu["pacotes"] == 55
    assert len(mu["janela"]) == 50
    assert mu["ultimo"]["A"]["corrente"] == 64.0
    soe_99 = [s for s in snap["soe"] if s["uri"] == "99/1"]
    assert soe_99 == []


def test_t21_99_2_timestamp_e_soe_em_mudanca() -> None:
    proc = _proc()
    p = _load("99_2_descrepante.json")
    assert "timestamp" in p and "timpeStamping" not in p
    out = proc.process_json_obj(p)
    assert out.status == "PROCESSADO"
    assert out.changed is True
    assert out.motivo == "ALTERACAO_99_2"

    out2 = proc.process_json_obj(p)
    assert out2.changed is False

    snap = proc.store.snapshot()
    mu = snap["medicao_por_mu"]["3"]
    assert mu["alteracao"]["variavelDescrepante"] == "corrente"
    assert mu["alteracao"]["faseDescrepante"] == "B"
    soe = [s for s in snap["soe"] if s["motivo"] == "ALTERACAO_99_2"]
    assert len(soe) == 1


def test_t21_formatos_invalidos() -> None:
    proc = _proc()
    base = _load("99_1_medicao.json")

    bad_dict = copy.deepcopy(base)
    bad_dict["medidas"] = {"A": {"corrente": 1.0}}
    out = proc.process_json_obj(bad_dict)
    assert out.status == "INVALIDO"
    assert out.motivo == "TIPO_INVALIDO"

    bad_fase = copy.deepcopy(base)
    bad_fase["medidas"][0]["fase"] = "X"
    out = proc.process_json_obj(bad_fase)
    assert out.status == "INVALIDO"
    assert out.motivo == "TIPO_INVALIDO"

    bad_bool = copy.deepcopy(base)
    bad_bool["medidas"][0]["corrente"] = True
    out = proc.process_json_obj(bad_bool)
    assert out.status == "INVALIDO"
    assert out.motivo == "TIPO_INVALIDO"

    text = json.dumps(base).replace("18.2", "NaN")
    out = proc.process_bytes(text.encode("utf-8"))
    assert out.status == "INVALIDO"
    assert out.motivo in {"JSON_INVALIDO", "TIPO_INVALIDO"}


def test_t21_sem_timestamp() -> None:
    proc = _proc()
    p = _load("99_1_medicao.json")
    del p["timpeStamping"]
    out = proc.process_json_obj(p)
    assert out.status == "INVALIDO"
    assert out.motivo == "CAMPO_AUSENTE"
