"""Aplicação FastAPI — receptor UDP inicia no lifespan (nunca no import)."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import Settings, get_settings
from app.logging_setup import log_structured, setup_logging, shutdown_logging
from app.runtime import AppRuntime

logger = logging.getLogger("ihm.main")


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    setup_logging(
        cfg.log_level,
        log_dir=cfg.log_dir,
        jsonl_enabled=cfg.log_jsonl_enabled,
    )
    runtime = AppRuntime.create(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        loop = asyncio.get_running_loop()
        runtime.hub.set_loop(loop)
        app.state.runtime = runtime
        runtime.start_threads()

        lag_stop = asyncio.Event()

        async def loop_lag_monitor() -> None:
            while not lag_stop.is_set():
                t0 = loop.time()
                await asyncio.sleep(0.1)
                lag_ms = (loop.time() - t0 - 0.1) * 1000.0
                runtime.metrics.note_loop_lag(max(0.0, lag_ms))
                with runtime.store.lock:
                    runtime.store.metricas["loop_lag_ms"] = (
                        runtime.metrics.loop_lag_summary()
                    )

        async def silence_monitor() -> None:
            while not lag_stop.is_set():
                await asyncio.sleep(1.0)
                for evento in runtime.store.check_silence_timeouts():
                    runtime.hub.publish_threadsafe(evento)

        lag_task = asyncio.create_task(loop_lag_monitor())
        silence_task = asyncio.create_task(silence_monitor())
        log_structured(
            logger,
            logging.INFO,
            "APP_START",
            message=(
                f"IHM Módulo 3 iniciado udp={cfg.udp_host}:{cfg.udp_port} "
                f"api={cfg.api_host}:{cfg.api_port}"
            ),
        )
        try:
            yield
        finally:
            lag_stop.set()
            lag_task.cancel()
            silence_task.cancel()
            await runtime.hub.close_all(code=1001)
            runtime.stop_threads()
            log_structured(
                logger,
                logging.INFO,
                "APP_STOP",
                message=(
                    f"IHM Módulo 3 finalizado "
                    f"uptime={time.monotonic() - runtime.started_mono:.1f}s"
                ),
            )
            shutdown_logging()

    app = FastAPI(title="IHM Módulo 3", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.state.runtime = runtime
    return app


# Instância padrão para uvicorn — threads só no lifespan.
app = create_app()
