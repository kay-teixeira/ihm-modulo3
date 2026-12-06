/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "pong";
export type T0 = number;
export type ServerTsMs = number;

export interface WsPong {
  type: Type;
  t0: T0;
  server_ts_ms: ServerTsMs;
  [k: string]: unknown;
}
