"""T25: comando de atuador — payload exato, PENDENTE→CONFIRMADO, timeout, 403/429/404/422, SOE ENVIADO."""

from __future__ import annotations

import contextlib
import json
import socket
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from app.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def cmd_env(tmp_path) -> Iterator[tuple]:
    get_settings.cache_clear()
    atuadores = tmp_path / "atuadores.json"
    atuadores.write_text('[{"id_rele": 1, "idMU": 1}]', encoding="utf-8")
    capture = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    capture.bind(("127.0.0.1", 0))
    capture.settimeout(1.0)
    tx_port = int(capture.getsockname()[1])
    settings = Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_reset=True,
        enable_commands=True,
        cmd_min_interval_ms=200,
        cmd_confirm_timeout_s=0.3,
        udp_broadcast_ip="127.0.0.1",
        udp_tx_port=tx_port,
        atuadores_file=str(atuadores),
        ws_heartbeat_s=30.0,
        metricas_push_s=30.0,
        telemetria_push_hz=0.1,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        for _ in range(50):
            if client.get("/api/health").json().get("udp_bound"):
                break
            time.sleep(0.02)
        yield client, tx_port, settings, capture
    capture.close()


def test_t25_payload_exato_e_confirmacao(cmd_env) -> None:
    client, _tx_port, _settings, capture = cmd_env
    r = client.post("/api/comandos/atuador", json={"id_rele": 1, "comando": "ABRIR"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["comando_pendente"]["estado"] == "PENDENTE"
    assert body["bytes_enviados"] > 0

    data, _addr = capture.recvfrom(65535)
    enviado = json.loads(data.decode("utf-8"))
    assert enviado == {"URI": "106/1", "id_rele": 1, "comando": "ABRIR"}

    soe = client.get("/api/state").json()["soe"]
    assert any(s["status"] == "ENVIADO" and s["motivo"] == "COMANDO_106_1" for s in soe)

    udp_port = int(client.get("/api/health").json()["udp_port"])
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.sendto(
        json.dumps({"URI": "106/2", "id_rele": 1, "estado_atual": "ABERTO"}).encode(),
        ("127.0.0.1", udp_port),
    )
    sock.close()
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        at = client.get("/api/atuadores").json()["atuadores"]
        item = next(a for a in at if a["id_rele"] == 1)
        ultimo = item.get("ultimo_comando") or {}
        if item.get("comando_pendente") is None and ultimo.get("estado") == "CONFIRMADO":
            break
        time.sleep(0.05)
    else:
        raise AssertionError("não confirmou")
    metrics = client.get("/api/metrics").json()
    assert metrics["comandos_confirmados"] >= 1


def test_t25_sem_confirmacao_timeout(cmd_env) -> None:
    client, _tx, _settings, capture = cmd_env
    assert (
        client.post(
            "/api/comandos/atuador", json={"id_rele": 1, "comando": "FECHAR"}
        ).status_code
        == 200
    )
    with contextlib.suppress(TimeoutError, OSError):
        capture.recvfrom(65535)
    rt = client.app.state.runtime
    with rt.store.lock:
        at = rt.store.atuadores["1"]
        assert at.comando_pendente is not None
        antigo = datetime.now(UTC) - timedelta(seconds=2.0)
        at.comando_pendente["enviado_iso"] = antigo.isoformat().replace("+00:00", "Z")
    eventos = rt.store.check_silence_timeouts()
    assert any(e["acao"] == "COMANDO_SEM_CONFIRMACAO" for e in eventos)
    assert client.get("/api/metrics").json()["comandos_sem_confirmacao"] >= 1


def test_t25_403_429_404_422(cmd_env) -> None:
    client, _tx, _settings, capture = cmd_env
    assert (
        client.post(
            "/api/comandos/atuador", json={"id_rele": 1, "comando": "X"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/comandos/atuador", json={"id_rele": 99, "comando": "ABRIR"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/comandos/atuador", json={"id_rele": 1, "comando": "ABRIR"}
        ).status_code
        == 200
    )
    with contextlib.suppress(TimeoutError, OSError):
        capture.recvfrom(65535)
    assert (
        client.post(
            "/api/comandos/atuador", json={"id_rele": 1, "comando": "FECHAR"}
        ).status_code
        == 429
    )

    get_settings.cache_clear()
    atu = client.app.state.runtime.settings.atuadores_file
    s2 = Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_commands=False,
        atuadores_file=atu,
        udp_broadcast_ip="127.0.0.1",
        udp_tx_port=0,
    )
    app2 = create_app(s2)
    with TestClient(app2) as c2:
        assert (
            c2.post(
                "/api/comandos/atuador", json={"id_rele": 1, "comando": "ABRIR"}
            ).status_code
            == 403
        )
