import { describe, expect, it } from "vitest";

import type {
  AlertaOscilacao,
  AlertaProtecao,
  AlertaRegional,
  EstadoSnapshot,
  SoeEntry,
} from "@/types/domain";
import {
  alertasParaCamadaMapa,
  alertasOscilacaoPainel,
  alertasRegionaisPainel,
} from "@/state/selectors";
import {
  initialState,
  listAlertas,
  listSoe,
  reducer,
  type AppState,
} from "@/state/reducer";

function regional(partial: Partial<AlertaRegional> = {}): AlertaRegional {
  return {
    alerta_id: "REG-1",
    tipo: "REGIONAL",
    uri: "105/1",
    estado: "ATIVO",
    reconhecido: false,
    area_afetada: "ZONA_LESTE",
    fora_de_foco: false,
    visivel_no_mapa: true,
    causa_raiz: "Falta_Energia",
    regra_disparada: "REGRA_1_VOLUME",
    qtd_consumidores_abertura: 612,
    qtd_consumidores_restabelecimento: null,
    poligono: [
      [-18.9068, -48.2517],
      [-18.9031, -48.2512],
      [-18.9033, -48.2483],
      [-18.9066, -48.2486],
    ],
    poligono_ultimo: null,
    marcador: [-18.90495, -48.24995],
    id_alarme_abertura: 1,
    id_alarme_restabelecimento: null,
    ts_abertura_src: "2026-10-27T10:00:00Z",
    ts_restabelecimento_src: null,
    duracao_s: null,
    rx_abertura_iso: "2026-12-03T22:00:00.120Z",
    atualizacoes: 0,
    ...partial,
  };
}

function oscilacao(partial: Partial<AlertaOscilacao> = {}): AlertaOscilacao {
  return {
    alerta_id: "OSC-123456",
    tipo: "OSCILACAO",
    uri: "105/2",
    estado: "ATIVO",
    reconhecido: false,
    id_consumidor: 123456,
    area_afetada: "ZONA_LESTE",
    fora_de_foco: false,
    causa_raiz: "Oscilacao_Intermitente",
    regra_disparada: "REGRA_2_OSCILACAO",
    frequencia_quedas: 3,
    ocorrencias: 1,
    ultimo_id_alarme: 3,
    ts_src: "2026-10-27T10:05:00Z",
    rx_iso: "2026-12-03T22:00:01.000Z",
    ...partial,
  };
}

function soe(partial: Partial<SoeEntry> = {}): SoeEntry {
  return {
    soe_id: 1,
    rx_iso: "2026-12-03T22:00:00.120Z",
    ts_src: "2026-10-27T10:00:00Z",
    uri: "105/1",
    id_alarme: 1,
    codigo_evento: 1,
    area_afetada: "ZONA_LESTE",
    status: "PROCESSADO",
    motivo: "REGIONAL_ABERTO",
    alerta_id: "REG-1",
    mensagem: "Falta_Energia em ZONA_LESTE",
    copias: 1,
    lat_proc_ms: 0.8,
    ...partial,
  };
}

function protecao(partial: Partial<AlertaProtecao> = {}): AlertaProtecao {
  return {
    alerta_id: "PROT-1",
    tipo: "PROTECAO",
    uri: "102/1",
    estado: "ATIVO",
    reconhecido: false,
    idMU: 1,
    tipo_falha: "ANSI_50",
    status_evento: "INICIO",
    repeticoes: 1,
    ts_inicio_src: "2026-10-27T10:00:00Z",
    ts_fim_src: null,
    rx_inicio_iso: "2026-12-04T01:00:00Z",
    rx_fim_iso: null,
    ...partial,
  };
}

function snapshotEstado(seq: number, alertas = [regional()]): EstadoSnapshot {
  return {
    seq,
    config: initialState.config,
    alertas,
    soe: [soe()],
    outros_modulos: {},
    medicao_por_mu: {},
    filtragem_mod4: null,
    atuadores: {},
    metricas: { processados: 1 },
  };
}

describe("reducer", () => {
  it("reaplicar o mesmo seq é idempotente", () => {
    let state = reducer(initialState, {
      type: "SNAPSHOT",
      msg: {
        type: "snapshot",
        seq: 5,
        server_ts_ms: 1,
        estado: snapshotEstado(5),
      },
    });
    const before = state;
    const evento = {
      type: "EVENTO" as const,
      msg: {
        type: "evento" as const,
        seq: 5,
        server_ts_ms: 2,
        acao: "REGIONAL_ABERTO",
        alerta: regional({ causa_raiz: "NAO_DEVE_APLICAR" }),
        soe: soe({ soe_id: 99, mensagem: "dup" }),
      },
    };
    state = reducer(state, evento);
    state = reducer(state, evento);
    expect(state.seq).toBe(5);
    const reg = state.alertasById["REG-1"];
    expect(reg.tipo).toBe("REGIONAL");
    if (reg.tipo === "REGIONAL") {
      expect(reg.causa_raiz).toBe("Falta_Energia");
    }
    expect(state.soeById[99]).toBeUndefined();
    expect(state).toEqual(before);
  });

  it("lacuna de seq marca needsResync", () => {
    let state = reducer(initialState, {
      type: "SNAPSHOT",
      msg: {
        type: "snapshot",
        seq: 1,
        server_ts_ms: 1,
        estado: snapshotEstado(1),
      },
    });
    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 4,
        server_ts_ms: 2,
        acao: "REGIONAL_ABERTO",
        alerta: regional({ alerta_id: "REG-9" }),
        soe: null,
      },
    });
    expect(state.needsResync).toBe(true);
    expect(state.seq).toBe(1);
    expect(state.alertasById["REG-9"]).toBeUndefined();
  });

  it("normalização remove polígono mantendo marcador regional", () => {
    let state: AppState = reducer(initialState, {
      type: "SNAPSHOT",
      msg: {
        type: "snapshot",
        seq: 1,
        server_ts_ms: 1,
        estado: snapshotEstado(1, [regional()]),
      },
    });
    const normalizado = regional({
      estado: "NORMALIZADO",
      poligono: null,
      poligono_ultimo: regional().poligono,
      id_alarme_restabelecimento: 2,
      marcador: [-18.90495, -48.24995],
    });
    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 2,
        server_ts_ms: 3,
        acao: "REGIONAL_NORMALIZADO",
        alerta: normalizado,
        soe: soe({ soe_id: 2, motivo: "REGIONAL_NORMALIZADO", codigo_evento: 0 }),
      },
    });
    const alerta = state.alertasById["REG-1"];
    expect(alerta.tipo).toBe("REGIONAL");
    if (alerta.tipo === "REGIONAL") {
      expect(alerta.poligono).toBeNull();
      expect(alerta.marcador).not.toBeNull();
      expect(alerta.estado).toBe("NORMALIZADO");
    }
  });

  it("deduplica SOE por soe_id", () => {
    let state = reducer(initialState, {
      type: "SNAPSHOT",
      msg: {
        type: "snapshot",
        seq: 0,
        server_ts_ms: 1,
        estado: snapshotEstado(0, []),
      },
    });
    const entry = soe({ soe_id: 10 });
    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 1,
        server_ts_ms: 2,
        acao: "REGIONAL_ABERTO",
        alerta: regional(),
        soe: entry,
      },
    });
    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 2,
        server_ts_ms: 3,
        acao: "REGIONAL_ABERTO",
        alerta: regional(),
        soe: entry,
      },
    });
    expect(listSoe(state).filter((s) => s.soe_id === 10)).toHaveLength(1);
  });

  it("camada do mapa não recebe alerta OSCILACAO", () => {
    const alertas = [
      regional(),
      oscilacao(),
      oscilacao({ alerta_id: "OSC-2", id_consumidor: 2, fora_de_foco: true }),
    ];
    const camada = alertasParaCamadaMapa(alertas, { exibirNormalizados: true });
    expect(camada.every((a) => a.tipo === "REGIONAL")).toBe(true);
    expect(camada.map((a) => a.alerta_id)).toEqual(["REG-1"]);
    expect(
      camada.find((a) => a.alerta_id.startsWith("OSC-")),
    ).toBeUndefined();
    expect(camada).toHaveLength(1);
  });

  it('filtro "Exibir fora de foco" do painel de Oscilações', () => {
    const alertas = [
      oscilacao({ fora_de_foco: false }),
      oscilacao({
        alerta_id: "OSC-54502",
        id_consumidor: 54502,
        fora_de_foco: true,
        area_afetada: "ZONA_SUDOESTE",
      }),
    ];
    const oculto = alertasOscilacaoPainel(alertas, {
      exibirForaDeFoco: false,
      zonaFiltro: null,
    });
    expect(oculto).toHaveLength(1);
    expect(oculto[0].alerta_id).toBe("OSC-123456");

    const visivel = alertasOscilacaoPainel(alertas, {
      exibirForaDeFoco: true,
      zonaFiltro: null,
    });
    expect(visivel).toHaveLength(2);
  });

  it("painel regional oculta fora_de_foco com a mesma opção", () => {
    const alertas = [
      regional({ alerta_id: "REG-1", fora_de_foco: false }),
      regional({
        alerta_id: "REG-SUL",
        area_afetada: "ZONA_SUL",
        fora_de_foco: true,
        visivel_no_mapa: false,
      }),
    ];
    expect(
      alertasRegionaisPainel(alertas, { exibirForaDeFoco: false }).map(
        (a) => a.alerta_id,
      ),
    ).toEqual(["REG-1"]);
    expect(
      alertasRegionaisPainel(alertas, { exibirForaDeFoco: true }),
    ).toHaveLength(2);
  });

  it("banner só para REGIONAL ATIVO não reconhecido no foco", () => {
    let state = reducer(initialState, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 1,
        server_ts_ms: 1,
        acao: "REGIONAL_ABERTO",
        alerta: regional({ fora_de_foco: true, visivel_no_mapa: false }),
        soe: soe({ soe_id: 1 }),
      },
    });
    expect(state.bannerAlertaId).toBeNull();

    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 2,
        server_ts_ms: 2,
        acao: "REGIONAL_ABERTO",
        alerta: regional({ alerta_id: "REG-2", id_alarme_abertura: 2 }),
        soe: soe({ soe_id: 2, id_alarme: 2 }),
      },
    });
    expect(state.bannerAlertaId).toBe("REG-2");

    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 3,
        server_ts_ms: 3,
        acao: "REGIONAL_NORMALIZADO",
        alerta: regional({
          alerta_id: "REG-2",
          estado: "NORMALIZADO",
          poligono: null,
        }),
        soe: soe({ soe_id: 3, motivo: "REGIONAL_NORMALIZADO", codigo_evento: 0 }),
      },
    });
    expect(state.bannerAlertaId).toBeNull();
  });

  it("RESET zera outros_modulos e estados de integração no reducer", () => {
    let state: AppState = {
      ...initialState,
      seq: 4,
      outros_modulos: {
        "99/1": {
          count: 3,
          taxa_pps: 1,
          ultimo_rx_iso: "2026-01-01T00:00:00Z",
          ultimo_payload: { URI: "99/1" },
        },
      },
      medicao_por_mu: {
        "1": {
          idMU: 1,
          idAtivo: "TR1",
          ultimo_rx_iso: "2026-01-01T00:00:00Z",
          pacotes: 1,
          ultimo: { ts_src: "2026-01-01T00:00:00Z" },
          janela: [],
          alteracao: null,
        },
      },
      filtragem_mod4: {
        eventos_total: 1,
        eventos_por_mu: [],
        timestamp: null,
        rx_iso: null,
        sem_comunicacao: false,
      },
      atuadores: {
        "1": {
          id_rele: 1,
          idMU: 1,
          estado_atual: "ABERTO",
          estado_comandado: null,
          falha_atuacao: false,
          ultimo_rx_iso: null,
          sem_comunicacao: false,
          comando_pendente: null,
          ultimo_comando: null,
        },
      },
      alertasById: { "REG-1": regional(), "PROT-1": protecao() },
    };
    state = reducer(state, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 5,
        server_ts_ms: 5,
        acao: "RESET",
        alerta: null,
        soe: null,
      },
    });
    expect(state.outros_modulos).toEqual({});
    expect(state.medicao_por_mu).toEqual({});
    expect(state.filtragem_mod4).toBeNull();
    expect(state.atuadores).toEqual({});
    expect(state.alertasById).toEqual({});
    expect(state.bannerAlertaId).toBeNull();
  });

  it("TELEMETRIA atualiza medicao e filtragem sem mudar seq", () => {
    let state = reducer(initialState, {
      type: "SNAPSHOT",
      msg: {
        type: "snapshot",
        seq: 3,
        server_ts_ms: 1,
        estado: snapshotEstado(3),
      },
    });
    state = reducer(state, {
      type: "TELEMETRIA",
      msg: {
        type: "telemetria",
        server_ts_ms: 99,
        medicao_por_mu: {
          "3": {
            idMU: 3,
            idAtivo: "TR3",
            ultimo_rx_iso: "2026-01-01T00:00:00Z",
            pacotes: 2,
            ultimo: { ts_src: "2026-01-01T00:00:00Z", A: { corrente: 1, tensao: 2 } },
            janela: [],
            alteracao: null,
          },
        },
        filtragem_mod4: {
          eventos_total: 0,
          eventos_por_mu: [],
          timestamp: null,
          rx_iso: "2026-01-01T00:00:00Z",
          sem_comunicacao: true,
        },
      },
    });
    expect(state.seq).toBe(3);
    expect(state.medicao_por_mu["3"].idAtivo).toBe("TR3");
    expect(state.filtragem_mod4?.sem_comunicacao).toBe(true);
  });

  it("mapa ignora PROTECAO e ATUACAO", () => {
    const alertas = [
      regional(),
      protecao(),
      {
        alerta_id: "ATU-1",
        tipo: "ATUACAO" as const,
        uri: "106/3" as const,
        estado: "ATIVO" as const,
        reconhecido: false,
        id_rele: 1,
        estado_comandado: "ABERTO",
        estado_atual: "FECHADO",
        ts_src: null,
        rx_iso: "2026-01-01T00:00:00Z",
      },
    ];
    const camada = alertasParaCamadaMapa(alertas, { exibirNormalizados: true });
    expect(camada.map((a) => a.alerta_id)).toEqual(["REG-1"]);
  });

  it("PROTECAO_INICIO gera banner", () => {
    const state = reducer(initialState, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 1,
        server_ts_ms: 1,
        acao: "PROTECAO_INICIO",
        alerta: protecao(),
        soe: soe({ uri: "102/1", motivo: "PROTECAO_INICIO", alerta_id: "PROT-1" }),
      },
    });
    expect(state.bannerAlertaId).toBe("PROT-1");
    expect(state.alertasById["PROT-1"].tipo).toBe("PROTECAO");
  });

  it("snapshot substitui estado (ressincronização)", () => {
    let state = reducer(initialState, {
      type: "EVENTO",
      msg: {
        type: "evento",
        seq: 1,
        server_ts_ms: 1,
        acao: "REGIONAL_ABERTO",
        alerta: regional({ alerta_id: "REG-OLD" }),
        soe: soe({ soe_id: 1 }),
      },
    });
    state = {
      ...state,
      needsResync: true,
    };
    state = reducer(state, {
      type: "SNAPSHOT",
      msg: {
        type: "snapshot",
        seq: 10,
        server_ts_ms: 9,
        estado: snapshotEstado(10, [regional({ alerta_id: "REG-NEW" })]),
      },
    });
    expect(state.needsResync).toBe(false);
    expect(state.seq).toBe(10);
    expect(listAlertas(state).map((a) => a.alerta_id)).toEqual(["REG-NEW"]);
  });
});
