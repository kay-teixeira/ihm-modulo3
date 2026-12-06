import type {
  Alerta,
  AtuadorEstado,
  EstadoConfig,
  EstadoSnapshot,
  FiltragemMod4,
  MedicaoMU,
  Metricas,
  OutroModuloInfo,
  SoeEntry,
  WsEventoMsg,
  WsHbMsg,
  WsMetricasMsg,
  WsSnapshotMsg,
  WsStatus,
  WsTelemetriaMsg,
} from "@/types/domain";

const SOE_MAX = 500;

export type UiPrefs = {
  exibirNormalizados: boolean;
  exibirForaDeFoco: boolean;
  zonaOscilacao: string | null;
  soeStatus: string | null;
  soeUri: string | null;
  soeZona: string | null;
  soeTexto: string;
  mostrarContornos: boolean;
  focusAlertaId: string | null;
};

export type AppState = {
  seq: number;
  config: EstadoConfig;
  alertasById: Record<string, Alerta>;
  soeById: Record<number, SoeEntry>;
  soeOrder: number[];
  outros_modulos: Record<string, OutroModuloInfo>;
  medicao_por_mu: Record<string, MedicaoMU>;
  filtragem_mod4: FiltragemMod4 | null;
  atuadores: Record<string, AtuadorEstado>;
  metricas: Metricas;
  wsStatus: WsStatus;
  needsResync: boolean;
  lastServerTsMs: number | null;
  last105AgeMs: number | null;
  lastLatProcMs: number | null;
  clockOffsetMs: number;
  ui: UiPrefs;
  bannerAlertaId: string | null;
};

export type AppAction =
  | { type: "WS_STATUS"; status: WsStatus }
  | { type: "SNAPSHOT"; msg: WsSnapshotMsg }
  | { type: "EVENTO"; msg: WsEventoMsg }
  | { type: "METRICAS"; msg: WsMetricasMsg }
  | { type: "TELEMETRIA"; msg: WsTelemetriaMsg }
  | { type: "HB"; msg: WsHbMsg }
  | { type: "SET_UI"; patch: Partial<UiPrefs> }
  | { type: "RESYNC_STATE"; estado: EstadoSnapshot }
  | { type: "CLEAR_RESYNC" }
  | { type: "SET_CLOCK_OFFSET"; offsetMs: number }
  | { type: "DISMISS_BANNER" };

const defaultConfig: EstadoConfig = {
  zona_foco: "ZONA_LESTE",
  centro: [-18.905, -48.25],
  zoom: 14,
  politica_outras_zonas: "log_only",
  deadline_alarme_ms: 500,
};

export const initialState: AppState = {
  seq: 0,
  config: defaultConfig,
  alertasById: {},
  soeById: {},
  soeOrder: [],
  outros_modulos: {},
  medicao_por_mu: {},
  filtragem_mod4: null,
  atuadores: {},
  metricas: {},
  wsStatus: "reconectando",
  needsResync: false,
  lastServerTsMs: null,
  last105AgeMs: null,
  lastLatProcMs: null,
  clockOffsetMs: 0,
  ui: {
    exibirNormalizados: false,
    exibirForaDeFoco: false,
    zonaOscilacao: null,
    soeStatus: null,
    soeUri: null,
    soeZona: null,
    soeTexto: "",
    mostrarContornos: true,
    focusAlertaId: null,
  },
  bannerAlertaId: null,
};

function applyEstado(state: AppState, estado: EstadoSnapshot): AppState {
  const alertasById: Record<string, Alerta> = {};
  for (const a of estado.alertas) {
    alertasById[a.alerta_id] = a;
  }
  const soeById: Record<number, SoeEntry> = {};
  const soeOrder: number[] = [];
  for (const s of estado.soe) {
    soeById[s.soe_id] = s;
    soeOrder.push(s.soe_id);
  }
  return {
    ...state,
    seq: estado.seq,
    config: estado.config,
    alertasById,
    soeById,
    soeOrder: soeOrder.slice(0, SOE_MAX),
    outros_modulos: estado.outros_modulos,
    medicao_por_mu: estado.medicao_por_mu ?? {},
    filtragem_mod4: estado.filtragem_mod4 ?? null,
    atuadores: estado.atuadores ?? {},
    metricas: estado.metricas,
    needsResync: false,
  };
}

function deriveLast105AndLat(
  state: AppState,
  estado: EstadoSnapshot,
): Partial<AppState> {
  const patch: Partial<AppState> = {};
  // SOE no snapshot vem mais recente primeiro (appendleft no backend).
  const soe105 = estado.soe.find((s) => s.uri === "105/1" || s.uri === "105/2");
  if (soe105?.rx_iso) {
    const t = Date.parse(soe105.rx_iso);
    if (!Number.isNaN(t)) {
      patch.last105AgeMs = t;
    }
  }
  if (soe105 && typeof soe105.lat_proc_ms === "number") {
    patch.lastLatProcMs = soe105.lat_proc_ms;
  } else {
    const latBag = estado.metricas["lat_proc_ms"];
    if (latBag && typeof latBag === "object" && latBag !== null) {
      const max = (latBag as { max?: unknown }).max;
      if (typeof max === "number" && max > 0) {
        patch.lastLatProcMs = max;
      }
    }
  }
  if (patch.last105AgeMs == null && state.last105AgeMs != null) {
    patch.last105AgeMs = state.last105AgeMs;
  }
  if (patch.lastLatProcMs == null && state.lastLatProcMs != null) {
    patch.lastLatProcMs = state.lastLatProcMs;
  }
  return patch;
}

function insertSoe(state: AppState, entry: SoeEntry): AppState {
  if (state.soeById[entry.soe_id]) {
    return state;
  }
  const soeById = { ...state.soeById, [entry.soe_id]: entry };
  const soeOrder = [entry.soe_id, ...state.soeOrder].slice(0, SOE_MAX);
  return { ...state, soeById, soeOrder };
}

export function reducer(state: AppState, action: AppAction): AppState {
  switch (action.type) {
    case "WS_STATUS":
      return { ...state, wsStatus: action.status };

    case "SNAPSHOT": {
      const applied = applyEstado(state, action.msg.estado);
      return {
        ...applied,
        ...deriveLast105AndLat(applied, action.msg.estado),
        lastServerTsMs: action.msg.server_ts_ms,
        wsStatus: "online",
      };
    }

    case "RESYNC_STATE": {
      const applied = applyEstado(state, action.estado);
      return { ...applied, ...deriveLast105AndLat(applied, action.estado) };
    }

    case "CLEAR_RESYNC":
      return { ...state, needsResync: false };

    case "EVENTO": {
      const { msg } = action;
      if (msg.seq <= state.seq) {
        return state; // idempotente: reaplicar mesmo seq
      }
      if (msg.seq > state.seq + 1) {
        return { ...state, needsResync: true, lastServerTsMs: msg.server_ts_ms };
      }

      const latFromMsg =
        typeof msg.lat_proc_ms === "number"
          ? msg.lat_proc_ms
          : msg.soe && typeof msg.soe.lat_proc_ms === "number"
            ? msg.soe.lat_proc_ms
            : null;

      const is105 =
        msg.alerta?.uri === "105/1" ||
        msg.alerta?.uri === "105/2" ||
        msg.soe?.uri === "105/1" ||
        msg.soe?.uri === "105/2" ||
        msg.acao.startsWith("REGIONAL_") ||
        msg.acao.startsWith("OSCILACAO_");

      let next: AppState = {
        ...state,
        seq: msg.seq,
        lastServerTsMs: msg.server_ts_ms,
        lastLatProcMs: latFromMsg != null ? latFromMsg : state.lastLatProcMs,
        last105AgeMs: is105 ? Date.now() : state.last105AgeMs,
      };

      if (msg.alerta) {
        const alertasById = {
          ...next.alertasById,
          [msg.alerta.alerta_id]: msg.alerta,
        };
        next = { ...next, alertasById };
        if (
          msg.acao === "REGIONAL_ABERTO" &&
          msg.alerta.tipo === "REGIONAL" &&
          msg.alerta.estado === "ATIVO" &&
          !msg.alerta.reconhecido &&
          !msg.alerta.fora_de_foco
        ) {
          next = { ...next, bannerAlertaId: msg.alerta.alerta_id };
        }
        if (
          (msg.acao === "PROTECAO_INICIO" || msg.acao === "ATUADOR_FALHA") &&
          msg.alerta.estado === "ATIVO" &&
          !msg.alerta.reconhecido
        ) {
          next = { ...next, bannerAlertaId: msg.alerta.alerta_id };
        }
        if (
          (msg.acao === "ALERTA_RECONHECIDO" && msg.alerta.reconhecido) ||
          (msg.acao === "REGIONAL_NORMALIZADO" &&
            msg.alerta.tipo === "REGIONAL") ||
          (msg.alerta.tipo === "REGIONAL" &&
            (msg.alerta.estado !== "ATIVO" ||
              msg.alerta.reconhecido ||
              msg.alerta.fora_de_foco)) ||
          ((msg.alerta.tipo === "PROTECAO" || msg.alerta.tipo === "ATUACAO") &&
            (msg.alerta.estado !== "ATIVO" || msg.alerta.reconhecido))
        ) {
          if (next.bannerAlertaId === msg.alerta.alerta_id) {
            next = { ...next, bannerAlertaId: null };
          }
        }
      }

      if (msg.soe) {
        next = insertSoe(next, msg.soe);
      }

      if (msg.acao === "RESET") {
        next = {
          ...next,
          alertasById: {},
          soeById: {},
          soeOrder: [],
          outros_modulos: {},
          medicao_por_mu: {},
          filtragem_mod4: null,
          atuadores: {},
          bannerAlertaId: null,
        };
      }

      return next;
    }

    case "TELEMETRIA": {
      return {
        ...state,
        medicao_por_mu: action.msg.medicao_por_mu ?? {},
        filtragem_mod4: action.msg.filtragem_mod4 ?? null,
        lastServerTsMs: action.msg.server_ts_ms,
      };
    }

    case "METRICAS": {
      const bag = action.msg.metricas["lat_proc_ms"];
      let lastLat = state.lastLatProcMs;
      if (bag && typeof bag === "object" && bag !== null) {
        const max = (bag as { max?: unknown; n?: unknown }).max;
        const n = (bag as { n?: unknown }).n;
        if (typeof n === "number" && n > 0 && typeof max === "number") {
          lastLat = max;
        }
      }
      return {
        ...state,
        metricas: action.msg.metricas,
        lastServerTsMs: action.msg.server_ts_ms,
        lastLatProcMs: lastLat,
      };
    }

    case "HB":
      return {
        ...state,
        lastServerTsMs: action.msg.server_ts_ms,
        wsStatus: "online",
      };

    case "SET_UI":
      return { ...state, ui: { ...state.ui, ...action.patch } };

    case "SET_CLOCK_OFFSET":
      return { ...state, clockOffsetMs: action.offsetMs };

    case "DISMISS_BANNER":
      return { ...state, bannerAlertaId: null };

    default:
      return state;
  }
}

export function listAlertas(state: AppState): Alerta[] {
  return Object.values(state.alertasById);
}

export function listSoe(state: AppState): SoeEntry[] {
  return state.soeOrder
    .map((id) => state.soeById[id])
    .filter((s): s is SoeEntry => s != null);
}
