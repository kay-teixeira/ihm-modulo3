/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "105/1";
export type IdAlarme = number;
export type Timestamp = string;
export type CodigoEvento = 0 | 1;
export type CausaRaiz = string;
export type RegraDisparada = string;
export type AreaAfetada = string;
export type QtdPacotesAssociados = number;
export type Poligono = [number | number, number | number][] | null;

/**
 * Payload UDP 105/1 — evento regional.
 */
export interface Payload105_1 {
  URI: Uri;
  id_alarme: IdAlarme;
  timestamp: Timestamp;
  codigo_evento: CodigoEvento;
  causa_raiz: CausaRaiz;
  regra_disparada: RegraDisparada;
  area_afetada: AreaAfetada;
  qtd_pacotes_associados: QtdPacotesAssociados;
  poligono?: Poligono;
  [k: string]: unknown;
}
