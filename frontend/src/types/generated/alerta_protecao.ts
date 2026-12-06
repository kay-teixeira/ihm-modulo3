/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type AlertaId = string;
export type Tipo = "PROTECAO";
export type Uri = "102/1";
export type Estado = "ATIVO" | "NORMALIZADO";
export type Reconhecido = boolean;
export type Idmu = number;
export type TipoFalha = string;
export type StatusEvento = string;
export type Repeticoes = number;
export type TsInicioSrc = string | null;
export type TsFimSrc = string | null;
export type RxInicioIso = string | null;
export type RxFimIso = string | null;

/**
 * Alerta 102/1 — sem campos de mapa.
 */
export interface AlertaProtecao {
  alerta_id: AlertaId;
  tipo: Tipo;
  uri: Uri;
  estado: Estado;
  reconhecido: Reconhecido;
  idMU: Idmu;
  tipo_falha: TipoFalha;
  status_evento: StatusEvento;
  repeticoes: Repeticoes;
  ts_inicio_src: TsInicioSrc;
  ts_fim_src: TsFimSrc;
  rx_inicio_iso: RxInicioIso;
  rx_fim_iso: RxFimIso;
}
