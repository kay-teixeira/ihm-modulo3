/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "99/1" | "99/2";
export type Idmu = number;
export type Idativo = string;
export type Numpct = number;
export type Timpestamping = string | null;
export type Timestamp = string | null;
export type Freqenvioms = number;
export type Fase = "A" | "B" | "C" | "N";
export type Tensao = number;
export type Corrente = number;
export type Angtensao = number;
export type Potapava = number;
export type Potreatvar = number;
export type Potrealw = number;
export type Fatorp = number;
export type Freq = number;
export type Medidas = MedidaFase[];
export type Variaveldescrepante = string | null;
export type Fasedescrepante = ("A" | "B" | "C" | "N") | null;

/**
 * Payload UDP 99/1 e 99/2 — medição (Módulo 1).
 */
export interface Payload99 {
  URI: Uri;
  idMU: Idmu;
  idAtivo: Idativo;
  numPct: Numpct;
  timpeStamping?: Timpestamping;
  timestamp?: Timestamp;
  freqEnvioMS: Freqenvioms;
  medidas: Medidas;
  variavelDescrepante?: Variaveldescrepante;
  faseDescrepante?: Fasedescrepante;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `Payload99`'s JSON-Schema
 * via the `definition` "MedidaFase".
 */
export interface MedidaFase {
  fase: Fase;
  tensao: Tensao;
  corrente: Corrente;
  angTensao: Angtensao;
  potApaVA: Potapava;
  potReatVAr: Potreatvar;
  potRealW: Potrealw;
  fatorP: Fatorp;
  freq: Freq;
  [k: string]: unknown;
}
