"""T15 / RT2.1: 5000 datagramas/s de 99/1 por 10 s sem travar HTTP/WS."""

from __future__ import annotations

import socket
import time
from collections.abc import Iterator

import pytest
from app.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def stress_client() -> Iterator[TestClient]:
    get_settings.cache_clear()
    settings = Settings(
        udp_host="127.0.0.1",
        udp_port=0,
        enable_reset=True,
        ws_heartbeat_s=30.0,
        metricas_push_s=30.0,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        for _ in range(50):
            if client.get("/api/health").json().get("udp_bound"):
                break
            time.sleep(0.02)
        yield client


def test_t15_udp_nao_bloqueia_http(stress_client: TestClient) -> None:
    """Metas não oficiais (configuráveis): health p95 < 100 ms; loop_lag_ms.p99 < 50 ms."""
    health_p95_limit_ms = 100.0
    loop_lag_p99_limit_ms = 50.0
    rate_pps = 5000
    duracao_s = 10.0

    health = stress_client.get("/api/health").json()
    assert health["udp_bound"] is True
    port = int(health["udp_port"])

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    payload = (
        b'{"URI":"99/1","idMU":1,"idAtivo":"TR1","numPct":1,'
        b'"timpeStamping":"2026-01-01T00:00:00Z","freqEnvioMS":100,'
        b'"medidas":[{"fase":"A","tensao":13800.0,"corrente":18.2,"angTensao":0.0,'
        b'"potApaVA":1.0,"potReatVAr":1.0,"potRealW":1.0,"fatorP":0.98,"freq":60.0}]}'
    )
    interval = 1.0 / rate_pps
    latencies: list[float] = []
    end = time.perf_counter() + duracao_s
    next_send = time.perf_counter()
    next_health = time.perf_counter()

    try:
        while time.perf_counter() < end:
            now = time.perf_counter()
            if now >= next_send:
                sock.sendto(payload, ("127.0.0.1", port))
                next_send += interval
                if next_send < now - 0.1:
                    next_send = now + interval
            if now >= next_health:
                t0 = time.perf_counter()
                r = stress_client.get("/api/health")
                latencies.append((time.perf_counter() - t0) * 1000.0)
                assert r.status_code == 200
                next_health = now + 0.05
            else:
                time.sleep(0.0002)
    finally:
        sock.close()

    assert latencies, "nenhuma amostra de /api/health"
    latencies_sorted = sorted(latencies)
    idx = max(0, int(len(latencies_sorted) * 0.95) - 1)
    p95 = latencies_sorted[idx]
    metrics = stress_client.get("/api/metrics").json()
    lag_p99 = float(metrics.get("loop_lag_ms", {}).get("p99", 0.0))

    assert p95 < health_p95_limit_ms, f"health p95={p95:.1f} ms (limite {health_p95_limit_ms})"
    assert lag_p99 < loop_lag_p99_limit_ms, (
        f"loop_lag_ms.p99={lag_p99:.1f} ms (limite {loop_lag_p99_limit_ms})"
    )
