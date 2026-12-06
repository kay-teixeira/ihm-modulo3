/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "106/2";
export type IdRele = number;
export type EstadoAtual = "ABERTO" | "FECHADO";

/**
 * Payload UDP 106/2 — estado do atuador (Módulo 6).
 */
export interface Payload106_2 {
  URI: Uri;
  id_rele: IdRele;
  estado_atual: EstadoAtual;
  [k: string]: unknown;
}
