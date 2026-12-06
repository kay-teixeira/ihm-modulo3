import type { Alerta, AlertaRegional, LatLon } from "@/types/domain";
import { isRegional } from "@/types/domain";

/** GeoJSON ring [lon, lat][] → Leaflet [lat, lon][]. */
export function geoJsonRingToLatLngs(ring: number[][]): LatLon[] {
  return ring.map(([lon, lat]) => [lat, lon]);
}

/** Camadas de mapa: só REGIONAL com geometria; OSCILACAO nunca entra. */
export function camadasMapaDeAlertas(
  alertas: readonly Alerta[],
): { poligonos: AlertaRegional[]; marcadores: AlertaRegional[] } {
  const regionais = alertas.filter(isRegional).filter((a) => a.visivel_no_mapa);
  return {
    poligonos: regionais.filter(
      (a) => a.estado === "ATIVO" && a.poligono != null && a.poligono.length >= 3,
    ),
    marcadores: regionais.filter((a) => a.marcador != null),
  };
}
