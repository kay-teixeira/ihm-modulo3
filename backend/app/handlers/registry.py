"""Registry de handlers por URI."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

from app.domain.state import StateStore


class UriHandler(Protocol):
    uris: Sequence[str]

    def handle(
        self,
        uri: str,
        payload: Any,
        *,
        store: StateStore,
        rx_iso: Any,
        lat_proc_ms: float,
        copias: int,
    ) -> dict[str, Any]:
        ...


class HandlerRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, UriHandler] = {}

    def register(self, handler: UriHandler) -> None:
        for uri in handler.uris:
            self._handlers[uri] = handler

    def get(self, uri: str) -> UriHandler | None:
        return self._handlers.get(uri)

    def known_uris(self) -> set[str]:
        return set(self._handlers.keys())


def build_default_registry() -> HandlerRegistry:
    from app.handlers.generic import GenericHandler
    from app.handlers.modulo1 import Modulo1Handler
    from app.handlers.modulo2 import Modulo2Handler
    from app.handlers.modulo4 import Modulo4Handler
    from app.handlers.modulo5 import Modulo5Handler
    from app.handlers.modulo6 import Modulo6Handler

    registry = HandlerRegistry()
    registry.register(Modulo1Handler())
    registry.register(Modulo2Handler())
    registry.register(Modulo4Handler())
    registry.register(Modulo5Handler())
    registry.register(Modulo6Handler())
    registry.register(GenericHandler())
    return registry
