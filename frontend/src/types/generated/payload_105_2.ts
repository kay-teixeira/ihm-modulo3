/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "105/2";
export type IdAlarme = number;
export type Timestamp = string;
export type CodigoEvento = 3;
export type CausaRaiz = string;
export type RegraDisparada = string;
export type IdConsumidor = number;
export type FrequenciaQuedas = number;

/**
 * Payload UDP 105/2 — oscilação pontual.
 */
export interface Payload105_2 {
  URI: Uri;
  id_alarme: IdAlarme;
  timestamp: Timestamp;
  codigo_evento: CodigoEvento;
  causa_raiz: CausaRaiz;
  regra_disparada: RegraDisparada;
  id_consumidor: IdConsumidor;
  frequencia_quedas: FrequenciaQuedas;
  [k: string]: unknown;
}
