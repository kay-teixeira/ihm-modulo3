"""T23: 104/1 — snapshot, lista vazia, sem SOE, sem_comunicacao."""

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


def test_t23_atualiza_e_lista_vazia_sem_soe() -> None:
    proc = _proc()
    p = _load("104_1_filtragem.json")
    out = proc.process_json_obj(p)
    assert out.status == "PROCESSADO"
    assert out.changed is False
    assert out.soe is None

    vazio = copy.deepcopy(p)
    vazio["eventos_total"] = 0
    vazio["eventos_por_mu"] = []
    out2 = proc.process_json_obj(vazio)
    assert out2.status == "PROCESSADO"

    snap = proc.store.snapshot()
    f4 = snap["filtragem_mod4"]
    assert f4 is not None
    assert f4["eventos_total"] == 0
    assert f4["eventos_por_mu"] == []
    assert f4["sem_comunicacao"] is False
    assert not any(s["uri"] == "104/1" for s in snap["soe"])


def test_t23_sem_comunicacao_apos_silencio() -> None:
    proc = _proc(mod4_silencio_s=0.2)
    p = _load("104_1_filtragem.json")
    assert proc.process_json_obj(p).status == "PROCESSADO"

    with proc.store.lock:
        assert proc.store.filtragem_mod4 is not None
        antigo = datetime.now(UTC) - timedelta(seconds=1.0)
        proc.store.filtragem_mod4["rx_iso"] = antigo.isoformat().replace("+00:00", "Z")

    eventos = proc.store.check_silence_timeouts()
    assert len(eventos) >= 1
    assert eventos[0]["acao"] == "MOD4_SEM_COMUNICACAO"
    snap = proc.store.snapshot()
    assert snap["filtragem_mod4"]["sem_comunicacao"] is True
    assert snap["metricas"]["mod4_sem_comunicacao"] >= 1

    assert proc.process_json_obj(p).status == "PROCESSADO"
    assert proc.store.snapshot()["filtragem_mod4"]["sem_comunicacao"] is False


def test_t23_campo_ausente_invalido() -> None:
    proc = _proc()
    p = _load("104_1_filtragem.json")
    del p["eventos_total"]
    out = proc.process_json_obj(p)
    assert out.status == "INVALIDO"
    assert out.motivo == "CAMPO_AUSENTE"
