/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "100/11";
export type Idmu = number;
export type Parametro = string;
export type Valor = number;
export type Reconhecimento = boolean;

/**
 * Pacote UDP 100/11 (formato confirmado pelo Módulo 1).
 */
export interface Payload100_11 {
  URI: Uri;
  idMU: Idmu;
  parametro: Parametro;
  valor: Valor;
  reconhecimento: Reconhecimento;
  [k: string]: unknown;
}
