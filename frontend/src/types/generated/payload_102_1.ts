/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "102/1";
export type Idmu = number;
export type TipoFalha = string;
export type StatusEvento = string;
export type Timestamp = string;

/**
 * Payload UDP 102/1 — proteção (Módulo 2).
 */
export interface Payload102_1 {
  URI: Uri;
  idMU: Idmu;
  tipo_falha: TipoFalha;
  status_evento: StatusEvento;
  timestamp: Timestamp;
  [k: string]: unknown;
}
