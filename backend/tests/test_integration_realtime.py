"""Integração etapa 3: UDP real (UDP_PORT=0) + REST/WS — T01–T08, T13–T14, T16–T19."""

from __future__ import annotations

import asyncio
import copy
import json
import socket
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from app.config import Settings, get_settings
from app.main import create_app
from app.realtime.hub import Hub
from app.realtime.metrics import MetricsRegistry
from fastapi.testclient import TestClient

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


def _restab(id_alarme: int = 2, area: str = "ZONA_LESTE") -> dict:
    payload = _load("105_1_restabelecimento.json")
    payload["id_alarme"] = id_alarme
    payload["area_afetada"] = area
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


@pytest.fixture
def settings() -> Settings:
    get_settings.cache_clear()
    return Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_reset=True,
        outras_zonas_politica="log_only",
        zona_foco="ZONA_LESTE",
        ws_client_queue_max=256,
        deadline_alarme_ms=500,
        ws_heartbeat_s=30.0,
        metricas_push_s=30.0,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)
    with TestClient(app) as test_client:
        # Aguarda bind UDP efêmero.
        for _ in range(50):
            health = test_client.get("/api/health").json()
            if health.get("udp_bound"):
                break
            time.sleep(0.02)
        yield test_client


def _udp_port(client: TestClient) -> int:
    health = client.get("/api/health").json()
    assert health["udp_bound"] is True
    port = int(health["udp_port"])
    assert port > 0
    return port


def _send_udp(port: int, payload: dict | bytes, copies: int = 1) -> None:
    data = (
        payload
        if isinstance(payload, bytes)
        else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    )
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for _ in range(copies):
            sock.sendto(data, ("127.0.0.1", port))
            time.sleep(0.002)
    finally:
        sock.close()


def _wait_until(predicate, timeout: float = 2.0, interval: float = 0.02) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(interval)
    raise AssertionError("timeout aguardando condição")


def _regionais(state: dict) -> list[dict]:
    return [a for a in state["alertas"] if a["tipo"] == "REGIONAL"]


def _oscs(state: dict) -> list[dict]:
    return [a for a in state["alertas"] if a["tipo"] == "OSCILACAO"]


def test_t01_udp_abertura_marcador_poligono(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _abertura(id_alarme=101))
    _wait_until(
        lambda: any(
            a.get("alerta_id") == "REG-101" and a.get("estado") == "ATIVO"
            for a in _regionais(client.get("/api/state").json())
        )
    )
    alerta = next(a for a in _regionais(client.get("/api/state").json()) if a["alerta_id"] == "REG-101")
    assert alerta["poligono"] is not None
    assert alerta["marcador"] is not None
    assert alerta["visivel_no_mapa"] is True


def test_t02_udp_rajada_tres_copias(client: TestClient) -> None:
    port = _udp_port(client)
    before = client.get("/api/metrics").json()
    _send_udp(port, _abertura(id_alarme=102), copies=3)
    _wait_until(
        lambda: client.get("/api/metrics").json()["processados"]
        >= before.get("processados", 0) + 1
    )
    metrics = client.get("/api/metrics").json()
    assert metrics["duplicados_descartados"] >= before.get("duplicados_descartados", 0) + 2
    state = client.get("/api/state").json()
    soe = [s for s in state["soe"] if s.get("id_alarme") == 102 and s["status"] == "PROCESSADO"]
    assert len(soe) == 1


def test_t03_udp_restabelecimento(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _abertura(id_alarme=201))
    _wait_until(lambda: any(a["alerta_id"] == "REG-201" for a in _regionais(client.get("/api/state").json())))
    _send_udp(port, _restab(id_alarme=202))
    _wait_until(
        lambda: any(
            a["alerta_id"] == "REG-201" and a["estado"] == "NORMALIZADO" and a["poligono"] is None
            for a in _regionais(client.get("/api/state").json())
        )
    )
    regs = [a for a in _regionais(client.get("/api/state").json()) if a["alerta_id"].startswith("REG-20")]
    assert len(regs) == 1
    assert regs[0]["id_alarme_restabelecimento"] == 202


def test_t04_udp_restab_orfao(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _restab(id_alarme=301))
    _wait_until(
        lambda: any(
            s.get("motivo") == "RESTABELECIMENTO_SEM_ABERTURA"
            for s in client.get("/api/state").json()["soe"]
        )
    )
    assert _regionais(client.get("/api/state").json()) == []


def test_t05_udp_fora_de_ordem(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _restab(id_alarme=402))
    _wait_until(
        lambda: any(
            s.get("motivo") == "RESTABELECIMENTO_SEM_ABERTURA" and s.get("id_alarme") == 402
            for s in client.get("/api/state").json()["soe"]
        )
    )
    _send_udp(port, _abertura(id_alarme=401))
    _wait_until(
        lambda: any(
            s.get("motivo") == "OBSOLETO_FORA_DE_ORDEM" and s.get("id_alarme") == 401
            for s in client.get("/api/diagnostico").json()["items"]
            + client.get("/api/state").json()["soe"]
        )
    )
    assert not any(a.get("estado") == "ATIVO" and a.get("poligono") for a in _regionais(client.get("/api/state").json()))


def test_t06_udp_reabertura(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _abertura(id_alarme=501, qtd=10))
    _wait_until(lambda: any(a["alerta_id"] == "REG-501" for a in _regionais(client.get("/api/state").json())))
    _send_udp(port, _abertura(id_alarme=505, poligono=POLIGONO_MAIOR, qtd=99))
    _wait_until(
        lambda: any(
            a["alerta_id"] == "REG-501" and a.get("atualizacoes") == 1 and a.get("qtd_consumidores_abertura") == 99
            for a in _regionais(client.get("/api/state").json())
        )
    )
    assert len([a for a in _regionais(client.get("/api/state").json()) if a["alerta_id"] == "REG-501"]) == 1


def test_t07_udp_oscilacao_sem_mapa(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _oscilacao(id_alarme=601, id_consumidor=123456))
    _wait_until(lambda: any(a["alerta_id"] == "OSC-123456" for a in _oscs(client.get("/api/state").json())))
    alerta = next(a for a in _oscs(client.get("/api/state").json()) if a["alerta_id"] == "OSC-123456")
    assert "marcador" not in alerta
    assert "poligono" not in alerta
    assert "visivel_no_mapa" not in alerta
    _send_udp(port, _oscilacao(id_alarme=602, id_consumidor=123456, freq=9))
    _wait_until(
        lambda: any(
            a["alerta_id"] == "OSC-123456" and a.get("ocorrencias") == 2
            for a in _oscs(client.get("/api/state").json())
        )
    )


def test_t08_udp_outras_zonas(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _abertura(id_alarme=701, area="ZONA_SUL"))
    _wait_until(lambda: any(a.get("area_afetada") == "ZONA_SUL" for a in _regionais(client.get("/api/state").json())))
    alerta = next(a for a in _regionais(client.get("/api/state").json()) if a["area_afetada"] == "ZONA_SUL")
    assert alerta["visivel_no_mapa"] is False
    assert alerta["fora_de_foco"] is True
    _send_udp(port, _oscilacao(id_alarme=702, id_consumidor=54502))
    _wait_until(lambda: any(a.get("id_consumidor") == 54502 for a in _oscs(client.get("/api/state").json())))
    osc = next(a for a in _oscs(client.get("/api/state").json()) if a["id_consumidor"] == 54502)
    assert osc["fora_de_foco"] is True


def test_t13_ws_snapshot_deltas_sem_perda(client: TestClient) -> None:
    port = _udp_port(client)
    areas = [
        "ZONA_LESTE",
        "ZONA_CENTRO",
        "ZONA_NORTE",
        "ZONA_SUL",
        "ZONA_OESTE",
    ]
    with client.websocket_connect("/ws") as ws:
        first = ws.receive_json()
        assert first["type"] == "snapshot"
        base_seq = int(first["seq"])
        events: list[dict] = []
        for i, area in enumerate(areas):
            _send_udp(port, _abertura(id_alarme=800 + i, area=area))
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and len(events) < 5:
            msg = ws.receive_json()
            if msg.get("type") == "evento" and msg.get("acao") in {
                "REGIONAL_ABERTO",
                "REGIONAL_ATUALIZADO",
            }:
                events.append(msg)
        assert len(events) >= 5
        # seq monotônico sem lacunas relativas ao fluxo observado
        last_seq = base_seq
        alertas = {a["alerta_id"]: a for a in first["estado"].get("alertas", [])}
        for ev in events:
            assert ev["seq"] == last_seq + 1
            last_seq = ev["seq"]
            if ev.get("alerta"):
                alertas[ev["alerta"]["alerta_id"]] = ev["alerta"]
        api = client.get("/api/state").json()
        assert api["seq"] >= last_seq
        api_ids = {a["alerta_id"] for a in api["alertas"]}
        for aid in alertas:
            assert aid in api_ids


def test_t14_cliente_lento_desconectado_1013(settings: Settings) -> None:
    """Cliente com fila cheia é fechado com 1013; processadora/REST seguem ok."""

    class FakeWS:
        def __init__(self) -> None:
            self.close_code: int | None = None

        async def close(self, code: int = 1000) -> None:
            self.close_code = code

        async def send_json(self, _msg: dict) -> None:
            return None

    async def scenario() -> None:
        cfg = settings.model_copy(update={"ws_client_queue_max": 1})
        metrics = MetricsRegistry()
        hub = Hub(cfg, metrics)
        loop = asyncio.get_running_loop()
        hub.set_loop(loop)
        fake = FakeWS()
        q: asyncio.Queue = asyncio.Queue(maxsize=1)
        client_conn = hub.register_client_unlocked(fake, q)  # type: ignore[arg-type]
        # Sem sender drenando: a segunda mensagem enche a fila.
        hub._publish({"type": "evento", "seq": 1, "acao": "REGIONAL_ABERTO"})
        hub._publish({"type": "evento", "seq": 2, "acao": "REGIONAL_ABERTO"})
        await asyncio.sleep(0.05)
        assert hub.ws_desconexoes_por_fila_cheia >= 1
        assert fake.close_code == 1013
        assert client_conn.closed

    asyncio.run(scenario())

    # App real continua processando UDP/REST após o cenário do hub.
    app = create_app(settings)
    with TestClient(app) as client:
        port = _udp_port(client)
        _send_udp(port, _abertura(id_alarme=9001))
        _wait_until(
            lambda: any(
                a.get("alerta_id") == "REG-9001"
                for a in _regionais(client.get("/api/state").json())
            )
        )
        assert client.get("/api/health").json()["udp_bound"] is True


def test_t16_ack_regional_e_oscilacao(client: TestClient) -> None:
    port = _udp_port(client)
    _send_udp(port, _abertura(id_alarme=1601))
    _wait_until(lambda: any(a["alerta_id"] == "REG-1601" for a in _regionais(client.get("/api/state").json())))
    r1 = client.post("/api/alertas/REG-1601/ack")
    assert r1.status_code == 200
    body = r1.json()
    assert body["ok"] is True
    assert body["alerta"]["reconhecido"] is True
    assert body["alerta"]["poligono"] is not None  # ack não remove polígono
    r2 = client.post("/api/alertas/REG-1601/ack")
    assert r2.status_code == 200  # idempotente
    assert client.post("/api/alertas/REG-NAOEXISTE/ack").status_code == 404

    _send_udp(port, _oscilacao(id_alarme=1602, id_consumidor=150001))
    _wait_until(lambda: any(a["alerta_id"] == "OSC-150001" for a in _oscs(client.get("/api/state").json())))
    ro = client.post("/api/alertas/OSC-150001/ack")
    assert ro.status_code == 200
    assert ro.json()["alerta"]["reconhecido"] is True


def test_t17_reset_flag(client: TestClient, settings: Settings) -> None:
    port = _udp_port(client)
    _send_udp(port, _abertura(id_alarme=1701))
    _wait_until(lambda: any(a["alerta_id"] == "REG-1701" for a in _regionais(client.get("/api/state").json())))
    _send_udp(port, _load("99_1_medicao.json"))
    _wait_until(lambda: "3" in client.get("/api/state").json().get("medicao_por_mu", {}))
    ok = client.post("/api/reset")
    assert ok.status_code == 200
    state = client.get("/api/state").json()
    assert state["alertas"] == []
    assert state["outros_modulos"] == {}
    assert state["medicao_por_mu"] == {}
    assert state["filtragem_mod4"] is None
    for at in state["atuadores"].values():
        assert at["estado_atual"] is None
        assert at["falha_atuacao"] is False


    # Flag desligada → 403
    get_settings.cache_clear()
    app2 = create_app(settings.model_copy(update={"enable_reset": False}))
    with TestClient(app2) as c2:
        assert c2.post("/api/reset").status_code == 403


def test_t18_percentis_e_deadline(client: TestClient) -> None:
    port = _udp_port(client)
    rt = client.app.state.runtime
    rt.settings.deadline_alarme_ms = 0  # artificialmente baixo
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        _send_udp(port, _abertura(id_alarme=1801))
        deadline = time.monotonic() + 3.0
        got_evento = False
        while time.monotonic() < deadline:
            msg = ws.receive_json()
            if msg.get("type") == "evento" and msg.get("acao") == "REGIONAL_ABERTO":
                got_evento = True
                break
        assert got_evento
    # Espera medição lat_rx_ws
    _wait_until(lambda: client.get("/api/metrics").json()["lat_rx_ws_ms"]["n"] >= 1)
    metrics = client.get("/api/metrics").json()
    for key in ("lat_proc_ms", "lat_rx_ws_ms", "lat_ui_ms", "lat_e2e_ms"):
        assert key in metrics
        assert set(metrics[key]) >= {"n", "p50", "p95", "p99", "max"}
    assert metrics["violacoes_deadline"] >= 1


def test_t19_porta_udp_ocupada() -> None:
    get_settings.cache_clear()
    holder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    holder.bind(("127.0.0.1", 0))
    occupied = holder.getsockname()[1]
    try:
        settings = Settings(
            udp_host="127.0.0.1",
            udp_port=occupied,
            enable_reset=False,
            ws_heartbeat_s=30.0,
            metricas_push_s=30.0,
        )
        app = create_app(settings)
        with TestClient(app) as client:
            health = client.get("/api/health").json()
            assert health["udp_bound"] is False
            assert health.get("udp_bind_error")
            assert "Falha ao bind UDP" in health["udp_bind_error"]
    finally:
        holder.close()
