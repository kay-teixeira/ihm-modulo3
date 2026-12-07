"""T27: eco de 106/1 e 100/11 — e confirmação 100/11 com reconhecimento=true."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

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
        {
            "URI": "100/11",
            "idMU": 1,
            "parametro": "taxa",
            "valor": 20,
            "reconhecimento": False,
        }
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


def test_t27_100_11_reconhecimento_com_pendente() -> None:
    proc = _proc()
    prep = proc.store.prepare_comando_medicao(
        id_mu=1,
        parametro="taxa",
        valor=20,
        rx_iso=datetime.now(UTC),
    )
    assert prep["ok"] is True
    out = proc.process_json_obj(
        {
            "URI": "100/11",
            "idMU": 1,
            "parametro": "taxa",
            "valor": 20,
            "reconhecimento": True,
        }
    )
    assert out.motivo == "PARAMETRO_CONFIRMADO"
    snap = proc.store.snapshot()
    assert snap["comando_medicao"]["estado"] == "CONFIRMADO"
    assert snap["metricas"]["comandos_confirmados"] >= 1
    assert any(s["motivo"] == "PARAMETRO_CONFIRMADO" for s in snap["soe"])
    assert snap["metricas"]["eco_enviados"] == 0


def test_t27_100_11_reconhecimento_sem_pendente() -> None:
    proc = _proc()
    out = proc.process_json_obj(
        {
            "URI": "100/11",
            "idMU": 9,
            "parametro": "taxa",
            "valor": 1,
            "reconhecimento": True,
        }
    )
    assert out.motivo == "RECONHECIMENTO_SEM_COMANDO"
    snap = proc.store.snapshot()
    assert snap["comando_medicao"] is None
    assert any(s["motivo"] == "RECONHECIMENTO_SEM_COMANDO" for s in snap["soe"])
    assert snap["metricas"]["eco_enviados"] == 0


def test_t27_100_11_timeout_sem_confirmacao() -> None:
    settings = Settings(
        atuadores_file="backend/config/nao_existe.json",
        cmd_confirm_timeout_s=0.05,
    )
    store = StateStore(settings)
    agora = datetime.now(UTC)
    store.prepare_comando_medicao(
        id_mu=1,
        parametro="taxa",
        valor=20,
        rx_iso=agora - timedelta(seconds=1),
    )
    eventos = store.check_silence_timeouts()
    assert any(e.get("acao") == "PARAMETRO_SEM_CONFIRMACAO" for e in eventos)
    assert store.snapshot()["comando_medicao"]["estado"] == "SEM_CONFIRMACAO"
