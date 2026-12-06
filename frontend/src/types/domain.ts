/** Tipos de domínio da UI — baseados nos schemas gerados. */

export type LatLon = [number, number];

export type AlertaRegional = {
  alerta_id: string;
  tipo: "REGIONAL";
  uri: "105/1";
  estado: "ATIVO" | "NORMALIZADO";
  reconhecido: boolean;
  area_afetada: string;
  fora_de_foco: boolean;
  visivel_no_mapa: boolean;
  causa_raiz: string;
  regra_disparada: string;
  qtd_consumidores_abertura: number;
  qtd_consumidores_restabelecimento: number | null;
  poligono: LatLon[] | null;
  poligono_ultimo: LatLon[] | null;
  marcador: LatLon | null;
  id_alarme_abertura: number;
  id_alarme_restabelecimento: number | null;
  ts_abertura_src: string;
  ts_restabelecimento_src: string | null;
  duracao_s: number | null;
  rx_abertura_iso: string;
  atualizacoes: number;
};

export type AlertaOscilacao = {
  alerta_id: string;
  tipo: "OSCILACAO";
  uri: "105/2";
  estado: "ATIVO";
  reconhecido: boolean;
  id_consumidor: number;
  area_afetada: string | null;
  fora_de_foco: boolean;
  causa_raiz: string;
  regra_disparada: string;
  frequencia_quedas: number;
  ocorrencias: number;
  ultimo_id_alarme: number;
  ts_src: string;
  rx_iso: string;
};

export type AlertaProtecao = {
  alerta_id: string;
  tipo: "PROTECAO";
  uri: "102/1";
  estado: "ATIVO" | "NORMALIZADO";
  reconhecido: boolean;
  idMU: number;
  tipo_falha: string;
  status_evento: string;
  repeticoes: number;
  ts_inicio_src: string | null;
  ts_fim_src: string | null;
  rx_inicio_iso: string | null;
  rx_fim_iso: string | null;
};

export type AlertaAtuacao = {
  alerta_id: string;
  tipo: "ATUACAO";
  uri: "106/3";
  estado: "ATIVO" | "NORMALIZADO";
  reconhecido: boolean;
  id_rele: number;
  estado_comandado: string;
  estado_atual: string;
  ts_src: string | null;
  rx_iso: string;
};

export type Alerta =
  | AlertaRegional
  | AlertaOscilacao
  | AlertaProtecao
  | AlertaAtuacao;

export type SoeEntry = {
  soe_id: number;
  rx_iso: string;
  ts_src: string | null;
  uri: string;
  id_alarme: number | null;
  codigo_evento: number | null;
  area_afetada: string | null;
  status: string;
  motivo: string;
  alerta_id: string | null;
  mensagem: string;
  copias: number;
  lat_proc_ms: number;
};

export type EstadoConfig = {
  zona_foco: string;
  centro: LatLon;
  zoom: number;
  politica_outras_zonas: "log_only" | "show_all" | "ignore";
  deadline_alarme_ms: number;
};

export type OutroModuloInfo = {
  count: number;
  taxa_pps: number;
  ultimo_rx_iso: string | null;
  ultimo_payload: Record<string, unknown> | string | null;
};

export type MedicaoAlteracao = {
  variavelDescrepante: string;
  faseDescrepante: string;
  ts_src?: string | null;
};

export type MedicaoMU = {
  idMU: number;
  idAtivo: string;
  ultimo_rx_iso: string;
  pacotes: number;
  ultimo: Record<string, unknown>;
  janela: Array<Record<string, unknown>>;
  alteracao: MedicaoAlteracao | null;
};

export type EventoPorMU = { idMU: number; qtd: number };

export type FiltragemMod4 = {
  eventos_total: number;
  eventos_por_mu: EventoPorMU[];
  timestamp: string | null;
  rx_iso: string | null;
  sem_comunicacao: boolean;
};

export type ComandoAtuadorInfo = {
  comando: "ABRIR" | "FECHAR";
  enviado_iso: string;
  estado: "PENDENTE" | "CONFIRMADO" | "SEM_CONFIRMACAO" | "FALHA_ATUACAO" | string;
  resolvido_iso?: string;
};

export type AtuadorEstado = {
  id_rele: number;
  idMU: number | null;
  estado_atual: "ABERTO" | "FECHADO" | null;
  estado_comandado: "ABERTO" | "FECHADO" | null;
  falha_atuacao: boolean;
  ultimo_rx_iso: string | null;
  sem_comunicacao: boolean;
  comando_pendente: ComandoAtuadorInfo | null;
  ultimo_comando: ComandoAtuadorInfo | null;
};

export type Metricas = Record<string, unknown>;

export type EstadoSnapshot = {
  seq: number;
  config: EstadoConfig;
  alertas: Alerta[];
  soe: SoeEntry[];
  outros_modulos: Record<string, OutroModuloInfo>;
  medicao_por_mu?: Record<string, MedicaoMU>;
  filtragem_mod4?: FiltragemMod4 | null;
  atuadores?: Record<string, AtuadorEstado>;
  metricas: Metricas;
};

export type WsSnapshotMsg = {
  type: "snapshot";
  seq: number;
  server_ts_ms: number;
  estado: EstadoSnapshot;
};

export type WsEventoMsg = {
  type: "evento";
  seq: number;
  server_ts_ms: number;
  t_rx_server_ms?: number | null;
  lat_proc_ms?: number | null;
  acao: string;
  alerta: Alerta | null;
  soe: SoeEntry | null;
};

export type WsMetricasMsg = {
  type: "metricas";
  server_ts_ms: number;
  metricas: Metricas;
};

export type WsTelemetriaMsg = {
  type: "telemetria";
  server_ts_ms: number;
  medicao_por_mu: Record<string, MedicaoMU>;
  filtragem_mod4: FiltragemMod4 | null;
};

export type WsHbMsg = {
  type: "hb";
  seq: number;
  server_ts_ms: number;
};

export type WsStatus = "online" | "reconectando" | "offline";

export function isRegional(a: Alerta): a is AlertaRegional {
  return a.tipo === "REGIONAL";
}

export function isOscilacao(a: Alerta): a is AlertaOscilacao {
  return a.tipo === "OSCILACAO";
}

export function isProtecao(a: Alerta): a is AlertaProtecao {
  return a.tipo === "PROTECAO";
}

export function isAtuacao(a: Alerta): a is AlertaAtuacao {
  return a.tipo === "ATUACAO";
}
