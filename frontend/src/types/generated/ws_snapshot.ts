/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type Type = "snapshot";
export type Seq = number;
export type ServerTsMs = number;
export type Seq1 = number;
export type ZonaFoco = string;
/**
 * @minItems 2
 * @maxItems 2
 */
export type Centro = [number | number, number | number];
export type Zoom = number;
export type PoliticaOutrasZonas = "log_only" | "show_all" | "ignore";
export type DeadlineAlarmeMs = number;
export type AlertaId = string;
export type Tipo = "REGIONAL";
export type Uri = "105/1";
export type Estado1 = "ATIVO" | "NORMALIZADO";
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
export type Estado2 = "ATIVO";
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
export type Estado3 = "ATIVO" | "NORMALIZADO";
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
export type Estado4 = "ATIVO" | "NORMALIZADO";
export type Reconhecido3 = boolean;
export type IdRele = number;
export type EstadoComandado = string;
export type EstadoAtual = string;
export type TsSrc1 = string | null;
export type RxIso1 = string;
export type Alertas = (AlertaRegional | AlertaOscilacao | AlertaProtecao | AlertaAtuacao)[];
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
export type LatProcMs = number;
export type Soe = SoeEntry[];
export type Count = number;
export type TaxaPps = number;
export type UltimoRxIso = string | null;
export type UltimoPayload =
  | {
      [k: string]: unknown;
    }
  | string
  | null;
export type Idmu1 = number;
export type Idativo = string;
export type UltimoRxIso1 = string;
export type Pacotes = number;
export type Janela = {
  [k: string]: unknown;
}[];
export type Variaveldescrepante = string;
export type Fasedescrepante = string;
export type TsSrc3 = string | null;
export type EventosTotal = number;
export type Idmu2 = number;
export type Qtd = number;
export type EventosPorMu = EventoPorMU[];
export type Timestamp = string | null;
export type RxIso3 = string | null;
export type SemComunicacao = boolean;
export type IdRele1 = number;
export type Idmu3 = number | null;
export type EstadoAtual1 = ("ABERTO" | "FECHADO") | null;
export type EstadoComandado1 = ("ABERTO" | "FECHADO") | null;
export type FalhaAtuacao = boolean;
export type UltimoRxIso2 = string | null;
export type SemComunicacao1 = boolean;
export type Comando = "ABRIR" | "FECHAR";
export type EnviadoIso = string;
export type Estado5 = "PENDENTE" | "CONFIRMADO" | "SEM_CONFIRMACAO" | "FALHA_ATUACAO";

export interface WsSnapshot {
  type: Type;
  seq: Seq;
  server_ts_ms: ServerTsMs;
  estado: Estado;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "Estado".
 */
export interface Estado {
  seq: Seq1;
  config: EstadoConfig;
  alertas: Alertas;
  soe: Soe;
  outros_modulos: OutrosModulos;
  medicao_por_mu?: MedicaoPorMu;
  filtragem_mod4?: FiltragemMod4 | null;
  atuadores?: Atuadores;
  metricas: Metricas;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "EstadoConfig".
 */
export interface EstadoConfig {
  zona_foco: ZonaFoco;
  centro: Centro;
  zoom: Zoom;
  politica_outras_zonas: PoliticaOutrasZonas;
  deadline_alarme_ms: DeadlineAlarmeMs;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "AlertaRegional".
 */
export interface AlertaRegional {
  alerta_id: AlertaId;
  tipo: Tipo;
  uri: Uri;
  estado: Estado1;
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
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "AlertaOscilacao".
 */
export interface AlertaOscilacao {
  alerta_id: AlertaId1;
  tipo: Tipo1;
  uri: Uri1;
  estado: Estado2;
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
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "AlertaProtecao".
 */
export interface AlertaProtecao {
  alerta_id: AlertaId2;
  tipo: Tipo2;
  uri: Uri2;
  estado: Estado3;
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
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "AlertaAtuacao".
 */
export interface AlertaAtuacao {
  alerta_id: AlertaId3;
  tipo: Tipo3;
  uri: Uri3;
  estado: Estado4;
  reconhecido: Reconhecido3;
  id_rele: IdRele;
  estado_comandado: EstadoComandado;
  estado_atual: EstadoAtual;
  ts_src: TsSrc1;
  rx_iso: RxIso1;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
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
  lat_proc_ms: LatProcMs;
  [k: string]: unknown;
}
export interface OutrosModulos {
  [k: string]: OutroModuloInfo;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "OutroModuloInfo".
 */
export interface OutroModuloInfo {
  count: Count;
  taxa_pps: TaxaPps;
  ultimo_rx_iso: UltimoRxIso;
  ultimo_payload: UltimoPayload;
  [k: string]: unknown;
}
export interface MedicaoPorMu {
  [k: string]: MedicaoMU;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "MedicaoMU".
 */
export interface MedicaoMU {
  idMU: Idmu1;
  idAtivo: Idativo;
  ultimo_rx_iso: UltimoRxIso1;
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
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "MedicaoAlteracao".
 */
export interface MedicaoAlteracao {
  variavelDescrepante: Variaveldescrepante;
  faseDescrepante: Fasedescrepante;
  ts_src?: TsSrc3;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "FiltragemMod4".
 */
export interface FiltragemMod4 {
  eventos_total: EventosTotal;
  eventos_por_mu: EventosPorMu;
  timestamp: Timestamp;
  rx_iso: RxIso3;
  sem_comunicacao: SemComunicacao;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "EventoPorMU".
 */
export interface EventoPorMU {
  idMU: Idmu2;
  qtd: Qtd;
  [k: string]: unknown;
}
export interface Atuadores {
  [k: string]: AtuadorEstado;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "AtuadorEstado".
 */
export interface AtuadorEstado {
  id_rele: IdRele1;
  idMU: Idmu3;
  estado_atual: EstadoAtual1;
  estado_comandado: EstadoComandado1;
  falha_atuacao: FalhaAtuacao;
  ultimo_rx_iso: UltimoRxIso2;
  sem_comunicacao: SemComunicacao1;
  comando_pendente?: ComandoAtuadorInfo | null;
  ultimo_comando?: ComandoAtuadorInfo | null;
  [k: string]: unknown;
}
/**
 * This interface was referenced by `WsSnapshot`'s JSON-Schema
 * via the `definition` "ComandoAtuadorInfo".
 */
export interface ComandoAtuadorInfo {
  comando: Comando;
  enviado_iso: EnviadoIso;
  estado: Estado5;
  [k: string]: unknown;
}
export interface Metricas {
  [k: string]: unknown;
}
