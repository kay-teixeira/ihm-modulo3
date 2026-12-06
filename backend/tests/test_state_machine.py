"""T01–T12 (unidade): máquina de estados / parser / dedup / handlers."""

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

POLIGONO_LESTE = [
    [-18.9068, -48.2517],
    [-18.9031, -48.2512],
    [-18.9033, -48.2483],
    [-18.9066, -48.2486],
]

POLIGONO_MAIOR = [
    [-18.9100, -48.2550],
    [-18.9000, -48.2550],
    [-18.9000, -48.2450],
    [-18.9100, -48.2450],
]


def _load(name: str) -> dict:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def _proc(**settings_kw: object) -> PipelineProcessor:
    settings = Settings(**settings_kw)  # type: ignore[arg-type]
    store = StateStore(settings)
    dedup = DedupStore(settings)
    return PipelineProcessor(store=store, settings=settings, dedup=dedup)


def _abertura(
    id_alarme: int = 1,
    area: str = "ZONA_LESTE",
    poligono: list | None = None,
    qtd: int = 612,
) -> dict:
    payload = _load("105_1_abertura.json")
    payload["id_alarme"] = id_alarme
    payload["area_afetada"] = area
    payload["qtd_pacotes_associados"] = qtd
    payload["poligono"] = poligono or copy.deepcopy(POLIGONO_LESTE)
    return payload


def _restab(
    id_alarme: int = 2,
    area: str = "ZONA_LESTE",
    poligono: list | None = None,
) -> dict:
    payload = _load("105_1_restabelecimento.json")
    payload["id_alarme"] = id_alarme
    payload["area_afetada"] = area
    if poligono is None:
        payload["poligono"] = copy.deepcopy(POLIGONO_LESTE)
    else:
        payload["poligono"] = poligono
    return payload


def _oscilacao(
    id_alarme: int = 3,
    id_consumidor: int = 123456,
    freq: int = 3,
) -> dict:
    payload = _load("105_2_oscilacao.json")
    payload["id_alarme"] = id_alarme
    payload["id_consumidor"] = id_consumidor
    payload["frequencia_quedas"] = freq
    return payload


def _regionais(store: StateStore) -> list[dict]:
    snap = store.snapshot()
    return [a for a in snap["alertas"] if a["tipo"] == "REGIONAL"]


def _oscs(store: StateStore) -> list[dict]:
    snap = store.snapshot()
    return [a for a in snap["alertas"] if a["tipo"] == "OSCILACAO"]


def test_t01_abertura_marcador_poligono() -> None:
    """C-01 / T01: 105/1 código 1 → marcador + polígono (ZONA_LESTE)."""
    p = _proc()
    out = p.process_json_obj(_abertura())
    assert out.status == "PROCESSADO"
    assert out.motivo == "REGIONAL_ABERTO"
    regs = _regionais(p.store)
    assert len(regs) == 1
    alerta = regs[0]
    assert alerta["estado"] == "ATIVO"
    assert alerta["area_afetada"] == "ZONA_LESTE"
    assert alerta["poligono"] is not None
    assert len(alerta["poligono"]) == 4
    assert alerta["marcador"] is not None
    assert alerta["visivel_no_mapa"] is True
    assert alerta["alerta_id"] == "REG-1"


def test_t02_rajada_tres_copias() -> None:
    """C-02 / T02: 3 cópias → processa 1×, 2 duplicatas, 1 SOE."""
    p = _proc()
    payload = _abertura()
    outcomes = [p.process_json_obj(payload) for _ in range(3)]
    assert outcomes[0].status == "PROCESSADO"
    assert outcomes[1].status == "DUPLICADO_DESCARTADO"
    assert outcomes[2].status == "DUPLICADO_DESCARTADO"
    snap = p.store.snapshot()
    assert snap["metricas"]["duplicados_descartados"] == 2
    assert snap["metricas"]["processados"] == 1
    soe_proc = [s for s in snap["soe"] if s["status"] == "PROCESSADO"]
    assert len(soe_proc) == 1
    assert soe_proc[0]["id_alarme"] == payload["id_alarme"]
    assert len(snap["soe"]) == 1  # duplicatas não entram no SOE
    assert len(_regionais(p.store)) == 1


def test_t03_restabelecimento_normaliza() -> None:
    """C-03 / T03: novo id_alarme, correlaciona por area_afetada; remove polígono; sem marcador novo."""
    p = _proc()
    abertura = _abertura(id_alarme=1, area="ZONA_LESTE")
    restab = _restab(id_alarme=2, area="ZONA_LESTE")
    assert restab["id_alarme"] != abertura["id_alarme"]  # D1: novo id_alarme
    assert restab["area_afetada"] == abertura["area_afetada"]

    p.process_json_obj(abertura)
    out = p.process_json_obj(restab)
    assert out.status == "PROCESSADO"
    assert out.motivo == "REGIONAL_NORMALIZADO"
    regs = _regionais(p.store)
    assert len(regs) == 1  # nenhum marcador/alerta novo (não cria REG-2)
    alerta = regs[0]
    assert alerta["alerta_id"] == "REG-1"  # correlacionado por area_afetada
    assert alerta["id_alarme_abertura"] == 1
    assert alerta["id_alarme_restabelecimento"] == 2
    assert alerta["estado"] == "NORMALIZADO"
    assert alerta["poligono"] is None  # polígono removido
    assert alerta["marcador"] is not None  # marcador original permanece
    assert p.store.ativo_por_area.get("ZONA_LESTE") is None


def test_t04_restab_sem_abertura() -> None:
    """C-04 / T04: restabelecimento órfão → idempotente, sem estado fantasma."""
    p = _proc()
    out = p.process_json_obj(_restab(id_alarme=10))
    assert out.status == "PROCESSADO"
    assert out.motivo == "RESTABELECIMENTO_SEM_ABERTURA"
    assert _regionais(p.store) == []
    assert p.store.ativo_por_area == {}
    snap = p.store.snapshot()
    assert any(s["motivo"] == "RESTABELECIMENTO_SEM_ABERTURA" for s in snap["soe"])


def test_t05_fora_de_ordem_sem_poligono_fantasma() -> None:
    """C-05 / T05: fechamento antes da abertura → sem polígono ativo (fantasma)."""
    p = _proc()
    # Fechamento (id=2) chega antes da abertura (id=1)
    p.process_json_obj(_restab(id_alarme=2))
    out = p.process_json_obj(_abertura(id_alarme=1))
    assert out.status == "IGNORADO"
    assert out.motivo == "OBSOLETO_FORA_DE_ORDEM"
    regs = _regionais(p.store)
    ativos = [a for a in regs if a["estado"] == "ATIVO"]
    assert ativos == []
    assert regs == []  # nenhum alerta regional criado
    assert p.store.ativo_por_area == {}
    assert not any(a.get("poligono") for a in regs)


def test_t06_reabertura_atualiza_sem_duplicar() -> None:
    """C-06 / T06: nova abertura na área ativa → atualiza, 1 alerta."""
    p = _proc()
    p.process_json_obj(_abertura(id_alarme=1, poligono=POLIGONO_LESTE, qtd=100))
    out = p.process_json_obj(
        _abertura(id_alarme=5, poligono=POLIGONO_MAIOR, qtd=900)
    )
    assert out.status == "PROCESSADO"
    assert out.motivo == "REGIONAL_ATUALIZADO"
    regs = _regionais(p.store)
    assert len(regs) == 1
    assert regs[0]["alerta_id"] == "REG-1"
    assert regs[0]["atualizacoes"] == 1
    assert regs[0]["qtd_consumidores_abertura"] == 900
    assert regs[0]["poligono"] == POLIGONO_MAIOR


def test_t07_oscilacao_sem_campos_mapa() -> None:
    """C-07 / T07: 105/2 no painel/SOE; sem marcador/poligono/visivel_no_mapa."""
    p = _proc()
    out1 = p.process_json_obj(_oscilacao(id_alarme=3, id_consumidor=123456))
    assert out1.status == "PROCESSADO"
    assert out1.motivo == "OSCILACAO_REGISTRADA"
    oscs = _oscs(p.store)
    assert len(oscs) == 1
    alerta = oscs[0]
    assert alerta["alerta_id"] == "OSC-123456"
    assert "marcador" not in alerta
    assert "poligono" not in alerta
    assert "visivel_no_mapa" not in alerta
    assert alerta["ocorrencias"] == 1

    out2 = p.process_json_obj(_oscilacao(id_alarme=4, id_consumidor=123456, freq=5))
    assert out2.status == "PROCESSADO"
    oscs = _oscs(p.store)
    assert len(oscs) == 1
    assert oscs[0]["ocorrencias"] == 2
    assert oscs[0]["frequencia_quedas"] == 5
    assert oscs[0]["ultimo_id_alarme"] == 4
    snap = p.store.snapshot()
    soe_osc = [s for s in snap["soe"] if s["uri"] == "105/2"]
    assert len(soe_osc) == 2


def test_t08_outras_zonas_politica_log_only() -> None:
    """C-08 / T08: zona fora do foco — log_only sem desenhar; 105/2 fora_de_foco."""
    p = _proc(outras_zonas_politica="log_only", zona_foco="ZONA_LESTE")
    out = p.process_json_obj(_abertura(id_alarme=1, area="ZONA_SUL"))
    assert out.status == "PROCESSADO"
    regs = _regionais(p.store)
    assert len(regs) == 1
    assert regs[0]["fora_de_foco"] is True
    assert regs[0]["visivel_no_mapa"] is False

    # 105/2 consumidor 54502 → ZONA_SUDOESTE (fora do foco)
    out2 = p.process_json_obj(_oscilacao(id_alarme=9, id_consumidor=54502))
    assert out2.status == "PROCESSADO"
    osc = _oscs(p.store)[0]
    assert osc["fora_de_foco"] is True
    assert osc["area_afetada"] == "ZONA_SUDOESTE"

    # política ignore
    p2 = _proc(outras_zonas_politica="ignore", zona_foco="ZONA_LESTE")
    out3 = p2.process_json_obj(_abertura(id_alarme=1, area="ZONA_SUL"))
    assert out3.status == "IGNORADO"
    assert out3.motivo == "ZONA_FORA_DE_FOCO"
    assert _regionais(p2.store) == []


def test_t09_malformados_parser() -> None:
    """C-09 / T09 (unidade): malformados → INVALIDO com motivo correto."""
    p = _proc()
    cases: list[tuple[bytes, str]] = [
        (b"", "DATAGRAMA_VAZIO"),
        (b"\xff\xfe", "ENCODING_INVALIDO"),
        (b'{"URI":"105/1"', "JSON_INVALIDO"),
        (b"NaN", "JSON_INVALIDO"),
        (b"[1,2,3]", "RAIZ_NAO_OBJETO"),
        (b'{"id_alarme":1}', "URI_AUSENTE"),
        (b'{"URI":"999/9"}', "URI_DESCONHECIDA"),
        (
            json.dumps({**_abertura(), "id_alarme": "1"}).encode(),
            "TIPO_INVALIDO",
        ),
        (
            json.dumps({**_abertura(), "id_alarme": True}).encode(),
            "TIPO_INVALIDO",
        ),
        (
            json.dumps({**_abertura(), "id_alarme": 1.5}).encode(),
            "TIPO_INVALIDO",
        ),
        (
            json.dumps({**_abertura(), "id_alarme": 0}).encode(),
            "ID_ALARME_INVALIDO",
        ),
        (
            json.dumps({**_abertura(), "codigo_evento": 7}).encode(),
            "CODIGO_EVENTO_NAO_SUPORTADO",
        ),
        (
            json.dumps({**_abertura(), "timestamp": "nao-e-data"}).encode(),
            "TIMESTAMP_INVALIDO",
        ),
        (
            json.dumps(
                {**_abertura(), "poligono": [[-18.9, -48.2], [-18.8, -48.2]]}
            ).encode(),
            "POLIGONO_INVALIDO",
        ),
        (
            json.dumps(
                {
                    **_abertura(),
                    "poligono": [[200.0, -48.2], [-18.8, -48.2], [-18.8, -48.1]],
                }
            ).encode(),
            "POLIGONO_INVALIDO",
        ),
        (
            json.dumps({**_abertura(), "causa_raiz": "x" * 5000}).encode(),
            "STRING_INVALIDA",
        ),
    ]
    for data, expected in cases:
        out = p.process_bytes(data)
        assert out.status == "INVALIDO", (data[:40], out.motivo)
        assert out.motivo == expected, (data[:40], out.motivo, expected)
    assert p.store.snapshot()["metricas"]["invalidos"] == len(cases)


def test_t10_uris_genericas_e_desconhecida() -> None:
    """C-10 / T10: URIs dedicadas com payloads reais; genéricos 100/11 e 106/1; desconhecida."""
    p = _proc()
    assert p.process_json_obj(_load("99_1_medicao.json")).status == "PROCESSADO"
    assert p.process_json_obj(_load("99_2_descrepante.json")).status == "PROCESSADO"
    assert p.process_json_obj(_load("102_1_protecao.json")).status == "PROCESSADO"
    assert p.process_json_obj(_load("104_1_filtragem.json")).status == "PROCESSADO"
    assert p.process_json_obj(_load("106_2_estado.json")).status == "PROCESSADO"
    assert p.process_json_obj(_load("106_3_falha.json")).status == "PROCESSADO"

    snap = p.store.snapshot()
    assert "3" in snap["medicao_por_mu"]
    assert any(a["tipo"] == "PROTECAO" for a in snap["alertas"])
    assert snap["filtragem_mod4"] is not None
    assert "1" in snap["atuadores"]

    for uri in ("100/11", "106/1"):
        out = p.process_json_obj({"URI": uri, "valor": 1})
        assert out.status == "PROCESSADO"
        assert out.motivo == "ECO_ENVIADO"
        assert out.changed is False
    assert p.store.snapshot()["metricas"]["eco_enviados"] >= 2
    assert "100/11" not in p.store.snapshot()["outros_modulos"]

    bad = p.process_json_obj({"URI": "77/7"})
    assert bad.status == "INVALIDO"
    assert bad.motivo == "URI_DESCONHECIDA"


def test_t11_campos_extras_ignorados() -> None:
    """C-11 / T11: campos extras ignorados (extra=ignore)."""
    p = _proc()
    payload = _abertura()
    payload["campo_extra_xyz"] = {"foo": 1}
    payload["outro"] = "bar"
    out = p.process_json_obj(payload)
    assert out.status == "PROCESSADO"
    assert out.motivo == "REGIONAL_ABERTO"


def test_t12_uri_minusculo_aceito() -> None:
    """C-11 / T12: chave `uri` minúscula aceita."""
    p = _proc()
    payload = _abertura()
    payload.pop("URI")
    payload["uri"] = "105/1"
    out = p.process_json_obj(payload)
    assert out.status == "PROCESSADO"
    assert out.motivo == "REGIONAL_ABERTO"
    assert _regionais(p.store)[0]["uri"] == "105/1"
