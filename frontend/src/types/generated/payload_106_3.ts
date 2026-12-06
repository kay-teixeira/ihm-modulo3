/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Uri = "106/3";
export type IdRele = number;
export type EstadoComandado = "ABERTO" | "FECHADO";
export type EstadoAtual = "ABERTO" | "FECHADO";

/**
 * Payload UDP 106/3 — falha de atuação (Módulo 6).
 */
export interface Payload106_3 {
  URI: Uri;
  id_rele: IdRele;
  estado_comandado: EstadoComandado;
  estado_atual: EstadoAtual;
  [k: string]: unknown;
}
