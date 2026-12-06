/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type EventosTotal = number;
export type Idmu = number;
export type Qtd = number;
export type EventosPorMu = EventoPorMU[];
export type Timestamp = string | null;
export type RxIso = string | null;
export type SemComunicacao = boolean;

export interface FiltragemMod4 {
  eventos_total: EventosTotal;
  eventos_por_mu: EventosPorMu;
  timestamp: Timestamp;
  rx_iso: RxIso;
  sem_comunicacao: SemComunicacao;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `FiltragemMod4`'s JSON-Schema
 * via the `definition` "EventoPorMU".
 */
export interface EventoPorMU {
  idMU: Idmu;
  qtd: Qtd;
  [k: string]: unknown;
}
