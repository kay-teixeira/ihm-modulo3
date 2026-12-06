/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "hb";
export type Seq = number;
export type ServerTsMs = number;

export interface WsHb {
  type: Type;
  seq: Seq;
  server_ts_ms: ServerTsMs;
  [k: string]: unknown;
}
