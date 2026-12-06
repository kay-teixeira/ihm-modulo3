"""T26: comando 100/11 — corpo enviado, validações e SOE ENVIADO."""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Iterator

import pytest
from app.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def med_env(tmp_path) -> Iterator[tuple]:
    get_settings.cache_clear()
    capture = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    capture.bind(("127.0.0.1", 0))
    capture.settimeout(1.0)
    tx_port = int(capture.getsockname()[1])
    settings = Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_reset=True,
        enable_commands=True,
        udp_broadcast_ip="127.0.0.1",
        udp_tx_port=tx_port,
        atuadores_file=str(tmp_path / "empty_atuadores.json"),
        ws_heartbeat_s=30.0,
        metricas_push_s=30.0,
        telemetria_push_hz=0.1,
    )
    (tmp_path / "empty_atuadores.json").write_text("[]", encoding="utf-8")
    app = create_app(settings)
    with TestClient(app) as client:
        for _ in range(50):
            if client.get("/api/health").json().get("udp_bound"):
                break
            time.sleep(0.02)
        yield client, capture
    capture.close()


def test_t26_100_11_enviado_e_soe(med_env) -> None:
    client, capture = med_env
    r = client.post(
        "/api/comandos/medicao",
        json={"idMU": 1, "parametro": "freqEnvioMS", "valor": 100.0},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["payload"] == {
        "URI": "100/11",
        "idMU": 1,
        "parametro": "freqEnvioMS",
        "valor": 100.0,
    }
    data, _ = capture.recvfrom(65535)
    enviado = json.loads(data.decode("utf-8"))
    assert enviado == body["payload"]
    soe = client.get("/api/state").json()["soe"]
    assert any(
        s["status"] == "ENVIADO" and s["motivo"] == "PARAMETRO_100_11" for s in soe
    )


def test_t26_validacoes(med_env) -> None:
    client, _capture = med_env
    assert (
        client.post(
            "/api/comandos/medicao",
            json={"idMU": 0, "parametro": "x", "valor": 1},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/comandos/medicao",
            json={"idMU": 1, "parametro": "", "valor": 1},
        ).status_code
        == 422
    )
