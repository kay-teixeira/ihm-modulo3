/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "metricas";
export type ServerTsMs = number;

export interface WsMetricas {
  type: Type;
  server_ts_ms: ServerTsMs;
  metricas: Metricas;
  [k: string]: unknown;
}
export interface Metricas {
  [k: string]: unknown;
}
