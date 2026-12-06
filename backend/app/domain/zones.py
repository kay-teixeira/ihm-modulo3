"""Zonas nominais (TR-05 / seção 2.2) e derivação por id_consumidor."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import ZONAS_PATH, get_settings


@dataclass(frozen=True, slots=True)
class Zona:
    codigo: str
    nome: str
    lat: float
    lon: float
    id_ini: int
    id_fim: int

    @property
    def centroide(self) -> list[float]:
        return [self.lat, self.lon]


def _load_zonas(path: Path = ZONAS_PATH) -> list[Zona]:
    raw: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return [
        Zona(
            codigo=item["codigo"],
            nome=item["nome"],
            lat=float(item["lat"]),
            lon=float(item["lon"]),
            id_ini=int(item["id_ini"]),
            id_fim=int(item["id_fim"]),
        )
        for item in raw
    ]


@lru_cache
def get_zonas() -> tuple[Zona, ...]:
    return tuple(_load_zonas())


def get_zona_by_codigo(codigo: str) -> Zona | None:
    code = codigo.strip().upper()
    for zona in get_zonas():
        if zona.codigo == code:
            return zona
    return None


def zona_por_consumidor(id_consumidor: int) -> Zona | None:
    for zona in get_zonas():
        if zona.id_ini <= id_consumidor <= zona.id_fim:
            return zona
    return None


def centro_mapa_foco() -> list[float]:
    settings = get_settings()
    zona = get_zona_by_codigo(settings.zona_foco)
    if zona is None:
        return [-18.905, -48.25]
    return zona.centroide


def contorno_nominal(zona: Zona, half_deg: float | None = None) -> list[list[float]]:
    half = half_deg if half_deg is not None else get_settings().zona_nominal_half_deg
    lat, lon = zona.lat, zona.lon
    return [
        [lat - half, lon - half],
        [lat - half, lon + half],
        [lat + half, lon + half],
        [lat + half, lon - half],
    ]


def zones_geojson() -> dict[str, Any]:
    """FeatureCollection GeoJSON com coordenadas [lon, lat]."""
    settings = get_settings()
    features: list[dict[str, Any]] = []
    for zona in get_zonas():
        ring_latlon = contorno_nominal(zona)
        ring_lonlat = [[lon, lat] for lat, lon in ring_latlon]
        ring_lonlat.append(ring_lonlat[0])
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "codigo": zona.codigo,
                    "nome": zona.nome,
                    "foco": zona.codigo == settings.zona_foco,
                    "id_ini": zona.id_ini,
                    "id_fim": zona.id_fim,
                    "centroide": zona.centroide,
                    "nominal": True,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [ring_lonlat],
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}
