/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "lat_report";
export type Seq = number;
export type AlertaId = string;
export type LatUiMs = number;
export type LatE2EMs = number;

export interface WsLatReport {
  type: Type;
  seq: Seq;
  alerta_id: AlertaId;
  lat_ui_ms: LatUiMs;
  lat_e2e_ms: LatE2EMs;
  [k: string]: unknown;
}
