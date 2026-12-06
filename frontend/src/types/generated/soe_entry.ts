/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type SoeId = number;
export type RxIso = string;
export type TsSrc = string | null;
export type Uri = string;
export type IdAlarme = number | null;
export type CodigoEvento = number | null;
export type AreaAfetada = string | null;
export type Status = string;
export type Motivo = string;
export type AlertaId = string | null;
export type Mensagem = string;
export type Copias = number;
export type LatProcMs = number;

export interface SoeEntry {
  soe_id: SoeId;
  rx_iso: RxIso;
  ts_src: TsSrc;
  uri: Uri;
  id_alarme: IdAlarme;
  codigo_evento: CodigoEvento;
  area_afetada: AreaAfetada;
  status: Status;
  motivo: Motivo;
  alerta_id: AlertaId;
  mensagem: Mensagem;
  copias: Copias;
  lat_proc_ms: LatProcMs;
  [k: string]: unknown;
}
