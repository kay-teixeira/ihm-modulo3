"""Deduplicação por id_alarme (D2/D3) — atômica na thread processadora."""

from __future__ import annotations

import hashlib
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Literal

from app.config import Settings, get_settings

DedupStatus = Literal["NEW", "DUPLICATE", "CONFLICT"]


@dataclass(slots=True)
class DedupEntry:
    id_alarme: int
    payload_hash: str
    first_seen_mono: float
    copias: int = 1


@dataclass(slots=True)
class DedupResult:
    status: DedupStatus
    entry: DedupEntry | None
    copias: int = 1


class DedupStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._entries: OrderedDict[int, DedupEntry] = OrderedDict()
        # Histograma de quantas cópias foram vistas ao "fechar" contagem (1/2/3+).
        self.eventos_com_1_copia = 0
        self.eventos_com_2_copias = 0
        self.eventos_com_3_copias = 0
        self.duplicados_descartados = 0
        self.conflitos = 0

    def reset(self) -> None:
        self._entries.clear()
        self.eventos_com_1_copia = 0
        self.eventos_com_2_copias = 0
        self.eventos_com_3_copias = 0
        self.duplicados_descartados = 0
        self.conflitos = 0

    def _purge_expired(self, now: float) -> None:
        ttl = self._settings.dedup_ttl_s
        while self._entries:
            _id, entry = next(iter(self._entries.items()))
            if now - entry.first_seen_mono <= ttl:
                break
            self._finalize_copy_stats(entry)
            self._entries.popitem(last=False)

    def _finalize_copy_stats(self, entry: DedupEntry) -> None:
        if entry.copias <= 1:
            self.eventos_com_1_copia += 1
        elif entry.copias == 2:
            self.eventos_com_2_copias += 1
        else:
            self.eventos_com_3_copias += 1

    def _evict_overflow(self) -> None:
        while len(self._entries) > self._settings.dedup_max_ids:
            _id, entry = self._entries.popitem(last=False)
            self._finalize_copy_stats(entry)

    @staticmethod
    def hash_payload(canonical_json: str) -> str:
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def check_and_register(
        self,
        id_alarme: int,
        canonical_json: str,
        *,
        now: float | None = None,
    ) -> DedupResult:
        mono = now if now is not None else time.monotonic()
        self._purge_expired(mono)
        payload_hash = self.hash_payload(canonical_json)

        existing = self._entries.get(id_alarme)
        if existing is None:
            entry = DedupEntry(
                id_alarme=id_alarme,
                payload_hash=payload_hash,
                first_seen_mono=mono,
                copias=1,
            )
            self._entries[id_alarme] = entry
            self._evict_overflow()
            return DedupResult(status="NEW", entry=entry, copias=1)

        # Move para o fim (LRU-ish por uso recente).
        self._entries.move_to_end(id_alarme)
        if existing.payload_hash != payload_hash:
            self.conflitos += 1
            if self._settings.dedup_on_conflict == "accept":
                existing.payload_hash = payload_hash
                existing.copias = 1
                return DedupResult(status="CONFLICT", entry=existing, copias=1)
            existing.copias += 1
            self.duplicados_descartados += 1
            return DedupResult(
                status="CONFLICT",
                entry=existing,
                copias=existing.copias,
            )

        existing.copias += 1
        self.duplicados_descartados += 1
        return DedupResult(
            status="DUPLICATE",
            entry=existing,
            copias=existing.copias,
        )

    def snapshot_copy_stats(self) -> dict[str, int]:
        """Estatísticas incluindo entradas ainda ativas (estimativa corrente)."""
        c1 = self.eventos_com_1_copia
        c2 = self.eventos_com_2_copias
        c3 = self.eventos_com_3_copias
        for entry in self._entries.values():
            if entry.copias <= 1:
                c1 += 1
            elif entry.copias == 2:
                c2 += 1
            else:
                c3 += 1
        return {
            "eventos_com_1_copia": c1,
            "eventos_com_2_copias": c2,
            "eventos_com_3_copias": c3,
            "duplicados_descartados": self.duplicados_descartados,
            "conflitos": self.conflitos,
            "ids_rastreados": len(self._entries),
        }
