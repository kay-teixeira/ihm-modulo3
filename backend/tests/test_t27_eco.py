"""T27: eco de 106/1 e 100/11 — não entram no SOE/estado; contam eco_enviados."""

from __future__ import annotations

from app.config import Settings
from app.domain.state import StateStore
from app.pipeline.dedup import DedupStore
from app.pipeline.processor import PipelineProcessor


def _proc() -> PipelineProcessor:
    settings = Settings(atuadores_file="backend/config/nao_existe.json")
    store = StateStore(settings)
    return PipelineProcessor(store=store, settings=settings, dedup=DedupStore(settings))


def test_t27_eco_106_1_e_100_11() -> None:
    proc = _proc()
    out1 = proc.process_json_obj({"URI": "106/1", "id_rele": 1, "comando": "ABRIR"})
    out2 = proc.process_json_obj(
        {"URI": "100/11", "idMU": 1, "parametro": "freqEnvioMS", "valor": 50.0}
    )
    assert out1.status == "PROCESSADO"
    assert out1.motivo == "ECO_ENVIADO"
    assert out1.changed is False
    assert out2.motivo == "ECO_ENVIADO"
    snap = proc.store.snapshot()
    assert snap["metricas"]["eco_enviados"] == 2
    assert not any(s["uri"] in {"106/1", "100/11"} for s in snap["soe"])
    assert "106/1" not in snap["outros_modulos"]
    assert "100/11" not in snap["outros_modulos"]
    assert snap["atuadores"] == {} or all(
        a.get("comando_pendente") is None for a in snap["atuadores"].values()
    )
