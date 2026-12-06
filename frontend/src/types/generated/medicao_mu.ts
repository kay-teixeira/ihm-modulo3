/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Idmu = number;
export type Idativo = string;
export type UltimoRxIso = string;
export type Pacotes = number;
export type Janela = {
  [k: string]: unknown;
}[];
export type Variaveldescrepante = string;
export type Fasedescrepante = string;
export type TsSrc = string | null;

export interface MedicaoMU {
  idMU: Idmu;
  idAtivo: Idativo;
  ultimo_rx_iso: UltimoRxIso;
  pacotes: Pacotes;
  ultimo: Ultimo;
  janela: Janela;
  alteracao?: MedicaoAlteracao | null;
  [k: string]: unknown;
}
export interface Ultimo {
  [k: string]: unknown;
}
/**
 * This interface was referenced by `MedicaoMU`'s JSON-Schema
 * via the `definition` "MedicaoAlteracao".
 */
export interface MedicaoAlteracao {
  variavelDescrepante: Variaveldescrepante;
  faseDescrepante: Fasedescrepante;
  ts_src?: TsSrc;
  [k: string]: unknown;
}
