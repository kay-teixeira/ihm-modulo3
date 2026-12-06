/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "evento";
export type Seq = number;
export type ServerTsMs = number;
export type TRxServerMs = number | null;
export type LatProcMs = number | null;
export type Acao = string;
export type Alerta = AlertaRegional | AlertaOscilacao | AlertaProtecao | AlertaAtuacao | null;
export type AlertaId = string;
export type Tipo = "REGIONAL";
export type Uri = "105/1";
export type Estado = "ATIVO" | "NORMALIZADO";
export type Reconhecido = boolean;
export type AreaAfetada = string;
export type ForaDeFoco = boolean;
export type VisivelNoMapa = boolean;
export type CausaRaiz = string;
export type RegraDisparada = string;
export type QtdConsumidoresAbertura = number;
export type QtdConsumidoresRestabelecimento = number | null;
export type Poligono = [number | number, number | number][] | null;
export type PoligonoUltimo = [number | number, number | number][] | null;
export type Marcador = [number | number, number | number] | null;
export type IdAlarmeAbertura = number;
export type IdAlarmeRestabelecimento = number | null;
export type TsAberturaSrc = string;
export type TsRestabelecimentoSrc = string | null;
export type DuracaoS = number | null;
export type RxAberturaIso = string;
export type Atualizacoes = number;
export type AlertaId1 = string;
export type Tipo1 = "OSCILACAO";
export type Uri1 = "105/2";
export type Estado1 = "ATIVO";
export type Reconhecido1 = boolean;
export type IdConsumidor = number;
export type AreaAfetada1 = string | null;
export type ForaDeFoco1 = boolean;
export type CausaRaiz1 = string;
export type RegraDisparada1 = string;
export type FrequenciaQuedas = number;
export type Ocorrencias = number;
export type UltimoIdAlarme = number;
export type TsSrc = string;
export type RxIso = string;
export type AlertaId2 = string;
export type Tipo2 = "PROTECAO";
export type Uri2 = "102/1";
export type Estado2 = "ATIVO" | "NORMALIZADO";
export type Reconhecido2 = boolean;
export type Idmu = number;
export type TipoFalha = string;
export type StatusEvento = string;
export type Repeticoes = number;
export type TsInicioSrc = string | null;
export type TsFimSrc = string | null;
export type RxInicioIso = string | null;
export type RxFimIso = string | null;
export type AlertaId3 = string;
export type Tipo3 = "ATUACAO";
export type Uri3 = "106/3";
export type Estado3 = "ATIVO" | "NORMALIZADO";
export type Reconhecido3 = boolean;
export type IdRele = number;
export type EstadoComandado = string;
export type EstadoAtual = string;
export type TsSrc1 = string | null;
export type RxIso1 = string;
export type SoeId = number;
export type RxIso2 = string;
export type TsSrc2 = string | null;
export type Uri4 = string;
export type IdAlarme = number | null;
export type CodigoEvento = number | null;
export type AreaAfetada2 = string | null;
export type Status = string;
export type Motivo = string;
export type AlertaId4 = string | null;
export type Mensagem = string;
export type Copias = number;
export type LatProcMs1 = number;

export interface WsEvento {
  type: Type;
  seq: Seq;
  server_ts_ms: ServerTsMs;
  t_rx_server_ms?: TRxServerMs;
  lat_proc_ms?: LatProcMs;
  acao: Acao;
  alerta: Alerta;
  soe: SoeEntry | null;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsEvento`'s JSON-Schema
 * via the `definition` "AlertaRegional".
 */
export interface AlertaRegional {
  alerta_id: AlertaId;
  tipo: Tipo;
  uri: Uri;
  estado: Estado;
  reconhecido: Reconhecido;
  area_afetada: AreaAfetada;
  fora_de_foco: ForaDeFoco;
  visivel_no_mapa: VisivelNoMapa;
  causa_raiz: CausaRaiz;
  regra_disparada: RegraDisparada;
  qtd_consumidores_abertura: QtdConsumidoresAbertura;
  qtd_consumidores_restabelecimento: QtdConsumidoresRestabelecimento;
  poligono: Poligono;
  poligono_ultimo: PoligonoUltimo;
  marcador: Marcador;
  id_alarme_abertura: IdAlarmeAbertura;
  id_alarme_restabelecimento: IdAlarmeRestabelecimento;
  ts_abertura_src: TsAberturaSrc;
  ts_restabelecimento_src: TsRestabelecimentoSrc;
  duracao_s: DuracaoS;
  rx_abertura_iso: RxAberturaIso;
  atualizacoes: Atualizacoes;
  [k: string]: unknown;
}
/**
 * Alerta 105/2 — sem campos de mapa (D5).
 *
 * This interface was referenced by `WsEvento`'s JSON-Schema
 * via the `definition` "AlertaOscilacao".
 */
export interface AlertaOscilacao {
  alerta_id: AlertaId1;
  tipo: Tipo1;
  uri: Uri1;
  estado: Estado1;
  reconhecido: Reconhecido1;
  id_consumidor: IdConsumidor;
  area_afetada: AreaAfetada1;
  fora_de_foco: ForaDeFoco1;
  causa_raiz: CausaRaiz1;
  regra_disparada: RegraDisparada1;
  frequencia_quedas: FrequenciaQuedas;
  ocorrencias: Ocorrencias;
  ultimo_id_alarme: UltimoIdAlarme;
  ts_src: TsSrc;
  rx_iso: RxIso;
}
/**
 * Alerta 102/1 — sem campos de mapa.
 *
 * This interface was referenced by `WsEvento`'s JSON-Schema
 * via the `definition` "AlertaProtecao".
 */
export interface AlertaProtecao {
  alerta_id: AlertaId2;
  tipo: Tipo2;
  uri: Uri2;
  estado: Estado2;
  reconhecido: Reconhecido2;
  idMU: Idmu;
  tipo_falha: TipoFalha;
  status_evento: StatusEvento;
  repeticoes: Repeticoes;
  ts_inicio_src: TsInicioSrc;
  ts_fim_src: TsFimSrc;
  rx_inicio_iso: RxInicioIso;
  rx_fim_iso: RxFimIso;
}
/**
 * Alerta 106/3 — falha de atuação, sem campos de mapa.
 *
 * This interface was referenced by `WsEvento`'s JSON-Schema
 * via the `definition` "AlertaAtuacao".
 */
export interface AlertaAtuacao {
  alerta_id: AlertaId3;
  tipo: Tipo3;
  uri: Uri3;
  estado: Estado3;
  reconhecido: Reconhecido3;
  id_rele: IdRele;
  estado_comandado: EstadoComandado;
  estado_atual: EstadoAtual;
  ts_src: TsSrc1;
  rx_iso: RxIso1;
}
/**
 * This interface was referenced by `WsEvento`'s JSON-Schema
 * via the `definition` "SoeEntry".
 */
export interface SoeEntry {
  soe_id: SoeId;
  rx_iso: RxIso2;
  ts_src: TsSrc2;
  uri: Uri4;
  id_alarme: IdAlarme;
  codigo_evento: CodigoEvento;
  area_afetada: AreaAfetada2;
  status: Status;
  motivo: Motivo;
  alerta_id: AlertaId4;
  mensagem: Mensagem;
  copias: Copias;
  lat_proc_ms: LatProcMs1;
  [k: string]: unknown;
}
