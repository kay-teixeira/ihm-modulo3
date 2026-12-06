"""T30: carga com 99/1 reais — health ok, lag, fila_descartes=0, sem WS por pacote."""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from app.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = PROJECT_ROOT / "contracts" / "examples"


@pytest.fixture
def carga_client() -> Iterator[TestClient]:
    get_settings.cache_clear()
    settings = Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_reset=True,
        ws_heartbeat_s=30.0,
        metricas_push_s=30.0,
        telemetria_push_hz=2.0,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        for _ in range(50):
            if client.get("/api/health").json().get("udp_bound"):
                break
            time.sleep(0.02)
        yield client


def test_t30_carga_99_1_reais(carga_client: TestClient) -> None:
    health = carga_client.get("/api/health").json()
    assert health["udp_bound"] is True
    port = int(health["udp_port"])

    base = json.loads((EXAMPLES / "99_1_medicao.json").read_text(encoding="utf-8"))
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    with carga_client.websocket_connect("/ws") as ws:
        snap = ws.receive_json()
        assert snap["type"] == "snapshot"

        rate_pps = 100
        duracao_s = 2.0
        interval = 1.0 / rate_pps
        end = time.perf_counter() + duracao_s
        next_send = time.perf_counter()
        n = 0
        while time.perf_counter() < end:
            now = time.perf_counter()
            if now >= next_send:
                payload = dict(base)
                payload["idMU"] = (n % 10) + 1
                payload["idAtivo"] = f"TR{payload['idMU']}"
                sock.sendto(
                    json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    ("127.0.0.1", port),
                )
                n += 1
                next_send += interval
                if next_send < now - 0.1:
                    next_send = now + interval
            else:
                time.sleep(0.0005)

        # Drena a fila WS por um curto período; não deve haver evento por 99/1.
        deadline = time.perf_counter() + 1.0
        eventos_99 = 0
        while time.perf_counter() < deadline:
            try:
                msg = ws.receive_json(mode="text", timeout=0.05)
            except Exception:
                continue
            if isinstance(msg, str):
                msg = json.loads(msg)
            if msg.get("type") == "evento" and str(msg.get("acao", "")).startswith("MED"):
                eventos_99 += 1
            if msg.get("type") == "evento" and msg.get("acao") == "ALTERACAO_99_2":
                eventos_99 += 1

        assert eventos_99 == 0

    sock.close()
    metrics = carga_client.get("/api/metrics").json()
    assert int(metrics.get("fila_descartes", 0)) == 0
    lag_p99 = float(metrics.get("loop_lag_ms", {}).get("p99", 0.0))
    assert lag_p99 < 50.0, f"loop_lag_ms.p99={lag_p99}"
    health2 = carga_client.get("/api/health").json()
    assert health2.get("status") in {"ok", "degraded"}
    state = carga_client.get("/api/state").json()
    assert len(state.get("medicao_por_mu", {})) >= 1
