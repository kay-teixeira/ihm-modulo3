/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type AlertaId = string;
export type Tipo = "OSCILACAO";
export type Uri = "105/2";
export type Estado = "ATIVO";
export type Reconhecido = boolean;
export type IdConsumidor = number;
export type AreaAfetada = string | null;
export type ForaDeFoco = boolean;
export type CausaRaiz = string;
export type RegraDisparada = string;
export type FrequenciaQuedas = number;
export type Ocorrencias = number;
export type UltimoIdAlarme = number;
export type TsSrc = string;
export type RxIso = string;

/**
 * Alerta 105/2 — sem campos de mapa (D5).
 */
export interface AlertaOscilacao {
  alerta_id: AlertaId;
  tipo: Tipo;
  uri: Uri;
  estado: Estado;
  reconhecido: Reconhecido;
  id_consumidor: IdConsumidor;
  area_afetada: AreaAfetada;
  fora_de_foco: ForaDeFoco;
  causa_raiz: CausaRaiz;
  regra_disparada: RegraDisparada;
  frequencia_quedas: FrequenciaQuedas;
  ocorrencias: Ocorrencias;
  ultimo_id_alarme: UltimoIdAlarme;
  ts_src: TsSrc;
  rx_iso: RxIso;
}
