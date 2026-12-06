"""T28: reset limpa medição, filtragem, atuadores e alertas novos."""

from __future__ import annotations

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


def test_t28_reset_limpa_estados_novos() -> None:
    settings = Settings(enable_reset=True)
    store = StateStore(settings)
    dedup = DedupStore(settings)
    proc = PipelineProcessor(store=store, settings=settings, dedup=dedup)

    proc.process_json_obj(_load("99_1_medicao.json"))
    proc.process_json_obj(_load("102_1_protecao.json"))
    proc.process_json_obj(_load("104_1_filtragem.json"))
    proc.process_json_obj(_load("106_2_estado.json"))
    proc.process_json_obj(_load("106_3_falha.json"))

    before = store.snapshot()
    assert before["medicao_por_mu"]
    assert before["filtragem_mod4"] is not None
    assert before["atuadores"]
    assert any(a["tipo"] == "PROTECAO" for a in before["alertas"])
    assert any(a["tipo"] == "ATUACAO" for a in before["alertas"])

    seq = store.reset()
    after = store.snapshot()
    assert after["seq"] == seq
    assert after["medicao_por_mu"] == {}
    assert after["filtragem_mod4"] is None
    # Relés do atuadores.json voltam no reset, sem falha/comando pendente.
    for at in after["atuadores"].values():
        assert at["falha_atuacao"] is False
        assert at["comando_pendente"] is None
        assert at["estado_atual"] is None
    assert after["alertas"] == []
    assert after["soe"] == []
