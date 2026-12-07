"""Rotas REST e WebSocket (seções 8.2–8.4)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from app.domain.models import ComandoAtuadorReq, ComandoMedicaoRequest
from app.domain.zones import zones_geojson
from app.runtime import AppRuntime

logger = logging.getLogger(__name__)

router = APIRouter()


def _runtime(request: Request) -> AppRuntime:
    return request.app.state.runtime


def _now_utc() -> datetime:
    return datetime.now(UTC)


@router.get("/api/health")
def api_health(request: Request) -> dict[str, Any]:
    return _runtime(request).health()


@router.get("/api/state")
def api_state(request: Request) -> dict[str, Any]:
    return _runtime(request).store.snapshot()


@router.get("/api/zones")
def api_zones() -> dict[str, Any]:
    return zones_geojson()


@router.get("/api/metrics")
def api_metrics(request: Request) -> dict[str, Any]:
    return _runtime(request).metrics_payload()


@router.get("/api/diagnostico")
def api_diagnostico(request: Request) -> dict[str, Any]:
    rt = _runtime(request)
    with rt.store.lock:
        items = list(rt.store.diagnostico)
    return {"items": items}


@router.get("/api/atuadores")
def api_atuadores(request: Request) -> dict[str, Any]:
    return {"atuadores": _runtime(request).store.list_atuadores()}


@router.post("/api/alertas/{alerta_id}/ack")
def api_ack(alerta_id: str, request: Request) -> JSONResponse:
    rt = _runtime(request)
    alerta = rt.store.acknowledge(alerta_id)
    if alerta is None:
        return JSONResponse({"ok": False, "detail": "alerta não encontrado"}, status_code=404)
    rt.hub.publish_threadsafe(
        {
            "type": "evento",
            "seq": rt.store.seq,
            "server_ts_ms": time.time() * 1000.0,
            "t_rx_server_ms": None,
            "lat_proc_ms": None,
            "acao": "ALERTA_RECONHECIDO",
            "alerta": alerta,
            "soe": None,
        }
    )
    return JSONResponse({"ok": True, "alerta": alerta})


@router.post("/api/comandos/atuador")
async def api_comando_atuador(
    body: ComandoAtuadorReq, request: Request
) -> JSONResponse:
    rt = _runtime(request)
    if not rt.settings.enable_commands:
        return JSONResponse(
            {"ok": False, "detail": "ENABLE_COMMANDS=false"}, status_code=403
        )
    if rt.sender is None:
        return JSONResponse(
            {"ok": False, "detail": "UDP TX indisponível"}, status_code=503
        )

    prep = rt.store.prepare_comando_atuador(
        id_rele=body.id_rele,
        comando=body.comando,
        rx_iso=_now_utc(),
    )
    if not prep.get("ok"):
        return JSONResponse(
            {"ok": False, "detail": prep.get("detail", "erro")},
            status_code=int(prep.get("http", 400)),
        )

    payload = prep["payload"]
    bytes_enviados = await asyncio.to_thread(rt.sender.send_json, payload)
    evento = prep.get("evento")
    if isinstance(evento, dict):
        rt.hub.publish_threadsafe(evento)
    return JSONResponse(
        {
            "ok": True,
            "comando_pendente": prep.get("comando_pendente"),
            "bytes_enviados": bytes_enviados,
        }
    )


@router.post("/api/comandos/medicao")
async def api_comando_medicao(
    body: ComandoMedicaoRequest, request: Request
) -> JSONResponse:
    rt = _runtime(request)
    if not rt.settings.enable_commands:
        return JSONResponse(
            {"ok": False, "detail": "ENABLE_COMMANDS=false"}, status_code=403
        )
    if rt.sender is None:
        return JSONResponse(
            {"ok": False, "detail": "UDP TX indisponível"}, status_code=503
        )

    prep = rt.store.prepare_comando_medicao(
        id_mu=body.idMU,
        parametro=body.parametro,
        valor=float(body.valor),
        rx_iso=_now_utc(),
    )
    if not prep.get("ok"):
        return JSONResponse(
            {"ok": False, "detail": prep.get("detail", "erro")},
            status_code=int(prep.get("http", 400)),
        )

    payload = prep["payload"]
    bytes_enviados = await asyncio.to_thread(rt.sender.send_json, payload)
    evento = prep.get("evento")
    if isinstance(evento, dict):
        rt.hub.publish_threadsafe(evento)
    return JSONResponse(
        {
            "ok": True,
            "bytes_enviados": bytes_enviados,
            "payload": payload,
        }
    )


@router.post("/api/reset")
def api_reset(request: Request) -> JSONResponse:
    rt = _runtime(request)
    if not rt.settings.enable_reset:
        return JSONResponse({"ok": False, "detail": "ENABLE_RESET=false"}, status_code=403)
    seq = rt.reset_all()
    return JSONResponse({"ok": True, "seq": seq})


@router.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    rt: AppRuntime = websocket.app.state.runtime
    await websocket.accept()

    client_q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(
        maxsize=rt.settings.ws_client_queue_max
    )

    # Sob o mesmo lock: registrar cliente + gerar snapshot com seq.
    with rt.store.lock:
        client = rt.hub.register_client_unlocked(websocket, client_q)
        estado = rt.store._snapshot_unlocked()
        seq = estado["seq"]

    rt.hub.attach_sender(client)
    snapshot_msg = {
        "type": "snapshot",
        "seq": seq,
        "server_ts_ms": time.time() * 1000.0,
        "estado": estado,
    }
    try:
        await client_q.put(snapshot_msg)
    except asyncio.QueueFull:
        await rt.hub._close_slow_client(client)
        return

    hb_task = asyncio.create_task(_heartbeat_loop(rt, client_q))
    met_task = asyncio.create_task(_metricas_loop(rt, client_q))
    tel_task = asyncio.create_task(_telemetria_loop(rt, client_q))

    try:
        while True:
            raw = await websocket.receive_json()
            if not isinstance(raw, dict):
                continue
            msg_type = raw.get("type")
            if msg_type == "ping":
                await websocket.send_json(
                    {
                        "type": "pong",
                        "t0": raw.get("t0"),
                        "server_ts_ms": time.time() * 1000.0,
                    }
                )
            elif msg_type == "lat_report":
                ui = float(raw.get("lat_ui_ms", 0.0))
                e2e = float(raw.get("lat_e2e_ms", 0.0))
                rt.metrics.lat_ui_ms.add(ui)
                rt.metrics.lat_e2e_ms.add(e2e)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.debug("ws desconectado", exc_info=True)
    finally:
        hb_task.cancel()
        met_task.cancel()
        tel_task.cancel()
        client.closed = True
        if client.sender_task and not client.sender_task.done():
            client.sender_task.cancel()
        rt.hub.unregister_client(client)


async def _heartbeat_loop(
    rt: AppRuntime,
    client_q: asyncio.Queue[dict[str, Any]],
) -> None:
    try:
        while True:
            await asyncio.sleep(rt.settings.ws_heartbeat_s)
            msg = {
                "type": "hb",
                "seq": rt.store.seq,
                "server_ts_ms": time.time() * 1000.0,
            }
            try:
                client_q.put_nowait(msg)
            except asyncio.QueueFull:
                return
    except asyncio.CancelledError:
        return


async def _metricas_loop(
    rt: AppRuntime,
    client_q: asyncio.Queue[dict[str, Any]],
) -> None:
    try:
        while True:
            await asyncio.sleep(rt.settings.metricas_push_s)
            msg = {
                "type": "metricas",
                "server_ts_ms": time.time() * 1000.0,
                "metricas": rt.metrics_payload(),
            }
            try:
                client_q.put_nowait(msg)
            except asyncio.QueueFull:
                return
    except asyncio.CancelledError:
        return


async def _telemetria_loop(
    rt: AppRuntime,
    client_q: asyncio.Queue[dict[str, Any]],
) -> None:
    hz = max(float(rt.settings.telemetria_push_hz), 0.1)
    interval = 1.0 / hz
    try:
        while True:
            await asyncio.sleep(interval)
            with rt.store.lock:
                payload = rt.store.telemetria_payload_unlocked()
            msg = {
                "type": "telemetria",
                "server_ts_ms": time.time() * 1000.0,
                "medicao_por_mu": payload["medicao_por_mu"],
                "filtragem_mod4": payload["filtragem_mod4"],
            }
            try:
                client_q.put_nowait(msg)
            except asyncio.QueueFull:
                return
    except asyncio.CancelledError:
        return
