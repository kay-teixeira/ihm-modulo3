"""T20: /api/state, WS snapshot/evento e /api/zones vs contratos Pydantic."""

from __future__ import annotations

import copy
import json
import socket
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from app.config import Settings, get_settings
from app.domain.models import Estado, WsEvento, WsSnapshot
from app.main import create_app
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = PROJECT_ROOT / "contracts" / "examples"

POLIGONO_LESTE = [
    [-18.9068, -48.2517],
    [-18.9031, -48.2512],
    [-18.9033, -48.2483],
    [-18.9066, -48.2486],
]


@pytest.fixture
def client() -> Iterator[TestClient]:
    get_settings.cache_clear()
    settings = Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_reset=True,
        zona_foco="ZONA_LESTE",
        zona_nominal_half_deg=0.02,
        ws_heartbeat_s=30.0,
        metricas_push_s=30.0,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        for _ in range(50):
            if test_client.get("/api/health").json().get("udp_bound"):
                break
            time.sleep(0.02)
        yield test_client


def _udp_port(client: TestClient) -> int:
    health = client.get("/api/health").json()
    assert health["udp_bound"] is True
    return int(health["udp_port"])


def _send_udp(port: int, payload: dict) -> None:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.sendto(data, ("127.0.0.1", port))
    finally:
        sock.close()


def _abertura(id_alarme: int = 2001) -> dict:
    payload = json.loads((EXAMPLES / "105_1_abertura.json").read_text(encoding="utf-8"))
    payload["id_alarme"] = id_alarme
    payload["poligono"] = copy.deepcopy(POLIGONO_LESTE)
    return payload


def test_t20_api_state_e_ws_validam_modelos(client: TestClient) -> None:
    port = _udp_port(client)

    estado_vazio = client.get("/api/state").json()
    Estado.model_validate(estado_vazio)

    with client.websocket_connect("/ws") as ws:
        snap = ws.receive_json()
        assert snap["type"] == "snapshot"
        WsSnapshot.model_validate(snap)

        _send_udp(port, _abertura())
        deadline = time.monotonic() + 3.0
        evento = None
        while time.monotonic() < deadline:
            msg = ws.receive_json()
            if msg.get("type") == "evento" and msg.get("acao") == "REGIONAL_ABERTO":
                evento = msg
                break
        assert evento is not None
        WsEvento.model_validate(evento)

    estado = client.get("/api/state").json()
    validated = Estado.model_validate(estado)
    assert any(a.alerta_id == "REG-2001" for a in validated.alertas)


def test_t20_api_zones_geojson_lon_lat(client: TestClient) -> None:
    body = client.get("/api/zones").json()
    assert body["type"] == "FeatureCollection"
    features = body["features"]
    assert len(features) == 6

    leste = next(f for f in features if f["properties"]["codigo"] == "ZONA_LESTE")
    assert leste["properties"]["nominal"] is True
    assert all(f["properties"].get("nominal") is True for f in features)

    ring = leste["geometry"]["coordinates"][0]
    first = ring[0]
    lon, lat = first[0], first[1]
    # Contorno nominal: [lat-0.02, lon-0.02] → GeoJSON [lon, lat]
    assert lon == pytest.approx(-48.27, abs=1e-6)
    assert lat == pytest.approx(-18.925, abs=1e-6)
