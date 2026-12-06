"""T24: 106/2 e 106/3 — estado, SOE em mudança, falha, silêncio, id_rele novo."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta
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


def test_t24_estado_soe_so_em_mudanca() -> None:
    proc = _proc()
    aberto = _load("106_2_estado.json")
    out = proc.process_json_obj(aberto)
    assert out.status == "PROCESSADO"
    assert out.changed is True
    assert out.motivo == "ATUADOR_ESTADO"

    out2 = proc.process_json_obj(aberto)
    assert out2.changed is False

    fechado = copy.deepcopy(aberto)
    fechado["estado_atual"] = "FECHADO"
    out3 = proc.process_json_obj(fechado)
    assert out3.changed is True
    snap = proc.store.snapshot()
    assert snap["atuadores"]["1"]["estado_atual"] == "FECHADO"
    # idMU vem de atuadores.json (padrão 1) ou null se arquivo vazio.
    assert "idMU" in snap["atuadores"]["1"]
    soe = [s for s in snap["soe"] if s["motivo"] == "ATUADOR_ESTADO"]
    assert len(soe) == 2


def test_t24_falha_e_limpeza() -> None:
    proc = _proc()
    falha = _load("106_3_falha.json")
    out = proc.process_json_obj(falha)
    assert out.status == "PROCESSADO"
    assert out.changed is True
    assert out.alerta is not None
    assert out.alerta["tipo"] == "ATUACAO"
    for forbidden in ("marcador", "poligono", "visivel_no_mapa"):
        assert forbidden not in out.alerta

    snap = proc.store.snapshot()
    assert snap["atuadores"]["1"]["falha_atuacao"] is True
    assert snap["metricas"]["falhas_atuacao"] >= 1

    limpa = {"URI": "106/2", "id_rele": 1, "estado_atual": "ABERTO"}
    out2 = proc.process_json_obj(limpa)
    assert out2.status == "PROCESSADO"
    snap2 = proc.store.snapshot()
    assert snap2["atuadores"]["1"]["falha_atuacao"] is False
    alerta = next(a for a in snap2["alertas"] if a["alerta_id"] == "ATU-1")
    assert alerta["estado"] == "NORMALIZADO"


def test_t24_sem_comunicacao_mantem_estado() -> None:
    proc = _proc(atuador_silencio_s=0.2)
    aberto = _load("106_2_estado.json")
    proc.process_json_obj(aberto)
    with proc.store.lock:
        at = proc.store.atuadores["1"]
        at.ultimo_rx_iso = datetime.now(UTC) - timedelta(seconds=1.0)

    eventos = proc.store.check_silence_timeouts()
    assert any(e["acao"] == "ATUADOR_SEM_COMUNICACAO" for e in eventos)
    snap = proc.store.snapshot()
    assert snap["atuadores"]["1"]["sem_comunicacao"] is True
    assert snap["atuadores"]["1"]["estado_atual"] == "ABERTO"


def test_t24_limite_reles() -> None:
    proc = _proc(max_reles=1)
    proc.process_json_obj(_load("106_2_estado.json"))
    outro = {"URI": "106/2", "id_rele": 99, "estado_atual": "FECHADO"}
    out = proc.process_json_obj(outro)
    assert out.status == "IGNORADO"
    assert out.motivo == "LIMITE_RELE"
