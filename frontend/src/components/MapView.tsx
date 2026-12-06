import { Fragment, useEffect, useMemo, useState } from "react";
import {
  MapContainer,
  Marker,
  Polygon,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import L from "leaflet";

import { useStore } from "@/state/store";
import type { AlertaRegional, LatLon } from "@/types/domain";
import { geoJsonRingToLatLngs } from "@/utils/geo";
import { formatLocal } from "@/utils/time";

type ZoneFeature = {
  type: "Feature";
  properties: {
    codigo: string;
    nome: string;
    foco: boolean;
    nominal: boolean;
  };
  geometry: {
    type: "Polygon";
    coordinates: number[][][];
  };
};

function RegionalPopup({ alerta }: { alerta: AlertaRegional }) {
  return (
    <div className="popup-card">
      <dl>
        <dt>alerta_id</dt>
        <dd>{alerta.alerta_id}</dd>
        <dt>URI</dt>
        <dd>{alerta.uri}</dd>
        <dt>Área</dt>
        <dd>{alerta.area_afetada || "(vazia)"}</dd>
        <dt>Estado</dt>
        <dd>{alerta.estado}</dd>
        <dt>Causa</dt>
        <dd>{alerta.causa_raiz}</dd>
        <dt>Regra</dt>
        <dd>{alerta.regra_disparada}</dd>
        <dt>Consumidores (abertura)</dt>
        <dd>{alerta.qtd_consumidores_abertura}</dd>
        <dt>Consumidores (restabelecimento)</dt>
        <dd>
          {alerta.qtd_consumidores_restabelecimento != null
            ? alerta.qtd_consumidores_restabelecimento
            : "(ainda sem restabelecimento)"}
        </dd>
        <dt>id_alarme abertura / restab.</dt>
        <dd>
          {alerta.id_alarme_abertura} /{" "}
          {alerta.id_alarme_restabelecimento != null
            ? alerta.id_alarme_restabelecimento
            : "(—)"}
        </dd>
        <dt>Timestamps origem</dt>
        <dd title={alerta.ts_abertura_src}>
          {formatLocal(alerta.ts_abertura_src)}
        </dd>
        <dt>Duração</dt>
        <dd>{alerta.duracao_s != null ? `${alerta.duracao_s} s` : "(—)"}</dd>
        <dt>Recebido em</dt>
        <dd title={alerta.rx_abertura_iso}>
          {formatLocal(alerta.rx_abertura_iso)}
        </dd>
        <dt>Marcador</dt>
        <dd>
          {alerta.marcador
            ? `${alerta.marcador[0].toFixed(5)}, ${alerta.marcador[1].toFixed(5)}`
            : "(—)"}
        </dd>
      </dl>
    </div>
  );
}

function MapSizeInvalidator({ container }: { container: HTMLElement | null }) {
  const map = useMap();
  useEffect(() => {
    if (!container) return;
    const sync = () => {
      map.invalidateSize({ animate: false });
    };
    sync();
    const ro = new ResizeObserver(() => sync());
    ro.observe(container);
    window.addEventListener("resize", sync);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", sync);
    };
  }, [map, container]);
  return null;
}

function FocusController({
  alertaId,
  alertas,
}: {
  alertaId: string | null;
  alertas: AlertaRegional[];
}) {
  const map = useMap();
  const { dispatch } = useStore();

  useEffect(() => {
    if (!alertaId) return;
    const a = alertas.find((x) => x.alerta_id === alertaId);
    if (!a) return;

    if (a.poligono && a.poligono.length >= 3) {
      const bounds = L.latLngBounds(a.poligono.map((p) => L.latLng(p[0], p[1])));
      map.flyToBounds(bounds.pad(0.2));
    } else if (a.marcador) {
      map.flyTo(a.marcador, Math.max(map.getZoom(), 15));
    }

    dispatch({ type: "SET_UI", patch: { focusAlertaId: null } });
  }, [alertaId, alertas, map, dispatch]);

  return null;
}
function markerIcon(estado: "ATIVO" | "NORMALIZADO"): L.DivIcon {
  const cls =
    estado === "ATIVO" ? "marker-dot marker-ativo" : "marker-dot marker-normalizado";
  return L.divIcon({
    className: "",
    html: `<div class="${cls}"></div>`,
    iconSize: [14, 14],
    iconAnchor: [7, 7],
  });
}

function InitialViewSync({ center, zoom }: { center: LatLon; zoom: number }) {
  const map = useMap();
  const lat = center[0];
  const lon = center[1];
  useEffect(() => {
    map.setView([lat, lon], zoom, { animate: false });
    // roda apenas na montagem inicial do mapa
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map]);
  return null;
}

export function MapView() {
  const { state, alertasMapa } = useStore();
  const [zones, setZones] = useState<ZoneFeature[]>([]);
  const [paneEl, setPaneEl] = useState<HTMLDivElement | null>(null);
  const tileUrl = import.meta.env.VITE_MAP_TILE_URL?.trim() || "";

  useEffect(() => {
    void fetch("/api/zones")
      .then((r) => r.json())
      .then((geo) => {
        if (geo?.features) setZones(geo.features as ZoneFeature[]);
      })
      .catch(() => setZones([]));
  }, []);

  const reducedMotion = useMemo(() => {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }, []);

  const center = state.config.centro as LatLon;
  const zoom = state.config.zoom;

  return (
    <div className="map-pane" ref={setPaneEl}>
      <MapContainer
        center={center}
        zoom={zoom}
        zoomControl
        attributionControl={false}
      >
        <MapSizeInvalidator container={paneEl} />
        <InitialViewSync center={center} zoom={zoom} />
        {tileUrl ? <TileLayer url={tileUrl} /> : null}
        {state.ui.mostrarContornos &&
          zones.map((z) => {
            const ring = z.geometry.coordinates[0] ?? [];
            const latlngs = geoJsonRingToLatLngs(ring);
            return (
              <Polygon
                key={z.properties.codigo}
                positions={latlngs}
                pathOptions={{
                  color: "#607d8b",
                  weight: 1,
                  dashArray: "4 4",
                  fillOpacity: 0.04,
                }}
              >
                <Popup>
                  Contorno nominal (não oficial): {z.properties.nome}
                </Popup>
              </Polygon>
            );
          })}

        {alertasMapa.map((alerta) => {
          const pulse =
            alerta.estado === "ATIVO" &&
            !alerta.reconhecido &&
            !reducedMotion;
          return (
            <Fragment key={alerta.alerta_id}>
              {alerta.poligono && alerta.poligono.length >= 3 ? (
                <Polygon
                  positions={alerta.poligono}
                  pathOptions={{
                    color: "#c62828",
                    fillColor: "#e57373",
                    fillOpacity: 0.35,
                    weight: 2,
                    className: pulse ? "poly-pulse" : undefined,
                  }}
                >
                  <Popup>
                    <RegionalPopup alerta={alerta} />
                  </Popup>
                </Polygon>
              ) : null}
              {alerta.marcador ? (
                <Marker
                  position={alerta.marcador}
                  icon={markerIcon(alerta.estado)}
                >
                  <Popup>
                    <RegionalPopup alerta={alerta} />
                  </Popup>
                </Marker>
              ) : null}
            </Fragment>
          );
        })}
        <FocusController
          alertaId={state.ui.focusAlertaId}
          alertas={alertasMapa}
        />
      </MapContainer>
    </div>
  );
}
