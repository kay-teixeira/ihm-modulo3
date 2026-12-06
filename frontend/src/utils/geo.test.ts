import { describe, expect, it } from "vitest";

import type { AlertaOscilacao, AlertaRegional } from "@/types/domain";
import { camadasMapaDeAlertas, geoJsonRingToLatLngs } from "@/utils/geo";

function regional(partial: Partial<AlertaRegional> = {}): AlertaRegional {
  return {
    alerta_id: "REG-1",
    tipo: "REGIONAL",
    uri: "105/1",
    estado: "ATIVO",
    reconhecido: false,
    area_afetada: "ZONA_LESTE",
    fora_de_foco: false,
    visivel_no_mapa: true,
    causa_raiz: "Falta_Energia",
    regra_disparada: "REGRA_1_VOLUME",
    qtd_consumidores_abertura: 10,
    qtd_consumidores_restabelecimento: null,
    poligono: [
      [-18.9, -48.25],
      [-18.91, -48.25],
      [-18.91, -48.24],
    ],
    poligono_ultimo: null,
    marcador: [-18.905, -48.245],
    id_alarme_abertura: 1,
    id_alarme_restabelecimento: null,
    ts_abertura_src: "2026-10-27T10:00:00Z",
    ts_restabelecimento_src: null,
    duracao_s: null,
    rx_abertura_iso: "2026-12-03T22:00:00Z",
    atualizacoes: 0,
    ...partial,
  };
}

function oscilacao(): AlertaOscilacao {
  return {
    alerta_id: "OSC-1",
    tipo: "OSCILACAO",
    uri: "105/2",
    estado: "ATIVO",
    reconhecido: false,
    id_consumidor: 1,
    area_afetada: "ZONA_LESTE",
    fora_de_foco: false,
    causa_raiz: "Oscilacao_Intermitente",
    regra_disparada: "REGRA_2_OSCILACAO",
    frequencia_quedas: 2,
    ocorrencias: 1,
    ultimo_id_alarme: 3,
    ts_src: "2026-10-27T10:05:00Z",
    rx_iso: "2026-12-03T22:00:01Z",
  };
}

describe("camadas do mapa", () => {
  it("REGIONAL ativo gera polígono; OSCILACAO não gera nenhuma camada", () => {
    const { poligonos, marcadores } = camadasMapaDeAlertas([
      regional(),
      oscilacao(),
    ]);
    expect(poligonos).toHaveLength(1);
    expect(poligonos[0].alerta_id).toBe("REG-1");
    expect(poligonos[0].poligono).not.toBeNull();
    expect(marcadores.every((m) => m.tipo === "REGIONAL")).toBe(true);
    expect(poligonos.map((p) => p.alerta_id)).not.toContain("OSC-1");
    expect(marcadores.map((m) => m.alerta_id)).not.toContain("OSC-1");
  });

  it("converte contorno GeoJSON [lon,lat] → Leaflet [lat,lon]", () => {
    // Contorno nominal de exemplo: lon=-48.25, lat=-18.905
    const ring = [
      [-48.27, -18.925],
      [-48.23, -18.925],
      [-48.23, -18.885],
      [-48.27, -18.885],
      [-48.27, -18.925],
    ];
    const latlngs = geoJsonRingToLatLngs(ring);
    expect(latlngs[0]).toEqual([-18.925, -48.27]);
    expect(latlngs[1]).toEqual([-18.925, -48.23]);
    expect(latlngs.every(([lat, lon]) => Math.abs(lat) < 90 && Math.abs(lon) > 40)).toBe(
      true,
    );
  });
});
