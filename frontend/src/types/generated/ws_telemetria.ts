/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "telemetria";
export type ServerTsMs = number;
export type FiltragemMod4 =
  | FiltragemMod41
  | {
      [k: string]: unknown;
    }
  | null;
export type EventosTotal = number;
export type Idmu = number;
export type Qtd = number;
export type EventosPorMu = EventoPorMU[];
export type Timestamp = string | null;
export type RxIso = string | null;
export type SemComunicacao = boolean;

export interface WsTelemetria {
  type: Type;
  server_ts_ms: ServerTsMs;
  medicao_por_mu: MedicaoPorMu;
  filtragem_mod4: FiltragemMod4;
  [k: string]: unknown;
}
export interface MedicaoPorMu {
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsTelemetria`'s JSON-Schema
 * via the `definition` "FiltragemMod4".
 */
export interface FiltragemMod41 {
  eventos_total: EventosTotal;
  eventos_por_mu: EventosPorMu;
  timestamp: Timestamp;
  rx_iso: RxIso;
  sem_comunicacao: SemComunicacao;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsTelemetria`'s JSON-Schema
 * via the `definition` "EventoPorMU".
 */
export interface EventoPorMU {
  idMU: Idmu;
  qtd: Qtd;
  [k: string]: unknown;
}
