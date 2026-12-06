/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type AlertaId = string;
export type Tipo = "ATUACAO";
export type Uri = "106/3";
export type Estado = "ATIVO" | "NORMALIZADO";
export type Reconhecido = boolean;
export type IdRele = number;
export type EstadoComandado = string;
export type EstadoAtual = string;
export type TsSrc = string | null;
export type RxIso = string;

/**
 * Alerta 106/3 — falha de atuação, sem campos de mapa.
 */
export interface AlertaAtuacao {
  alerta_id: AlertaId;
  tipo: Tipo;
  uri: Uri;
  estado: Estado;
  reconhecido: Reconhecido;
  id_rele: IdRele;
  estado_comandado: EstadoComandado;
  estado_atual: EstadoAtual;
  ts_src: TsSrc;
  rx_iso: RxIso;
}
