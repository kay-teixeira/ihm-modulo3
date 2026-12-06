/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "104/1";
export type EventosTotal = number;
export type Idmu = number;
export type Qtd = number;
export type EventosPorMu = EventoPorMU[];
export type Timestamp = string;

/**
 * Payload UDP 104/1 — filtragem (Módulo 4).
 */
export interface Payload104_1 {
  URI: Uri;
  eventos_total: EventosTotal;
  eventos_por_mu: EventosPorMu;
  timestamp: Timestamp;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `Payload104_1`'s JSON-Schema
 * via the `definition` "EventoPorMU".
 */
export interface EventoPorMU {
  idMU: Idmu;
  qtd: Qtd;
  [k: string]: unknown;
}
