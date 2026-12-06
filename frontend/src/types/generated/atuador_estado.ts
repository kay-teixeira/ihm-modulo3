/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type IdRele = number;
export type Idmu = number | null;
export type EstadoAtual = ("ABERTO" | "FECHADO") | null;
export type EstadoComandado = ("ABERTO" | "FECHADO") | null;
export type FalhaAtuacao = boolean;
export type UltimoRxIso = string | null;
export type SemComunicacao = boolean;
export type Comando = "ABRIR" | "FECHAR";
export type EnviadoIso = string;
export type Estado = "PENDENTE" | "CONFIRMADO" | "SEM_CONFIRMACAO" | "FALHA_ATUACAO";

export interface AtuadorEstado {
  id_rele: IdRele;
  idMU: Idmu;
  estado_atual: EstadoAtual;
  estado_comandado: EstadoComandado;
  falha_atuacao: FalhaAtuacao;
  ultimo_rx_iso: UltimoRxIso;
  sem_comunicacao: SemComunicacao;
  comando_pendente?: ComandoAtuadorInfo | null;
  ultimo_comando?: ComandoAtuadorInfo | null;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `AtuadorEstado`'s JSON-Schema
 * via the `definition` "ComandoAtuadorInfo".
 */
export interface ComandoAtuadorInfo {
  comando: Comando;
  enviado_iso: EnviadoIso;
  estado: Estado;
  [k: string]: unknown;
}
