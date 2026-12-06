import type { Dispatch } from "react";

import type { AppAction } from "@/state/reducer";
import type { EstadoSnapshot, WsStatus } from "@/types/domain";

type Handlers = {
  dispatch: Dispatch<AppAction>;
  onNeedsResync: () => void;
  getClockOffset: () => number;
};

function wsUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws`;
}

export class SupervisorySocket {
  private ws: WebSocket | null = null;
  private closedByUser = false;
  private backoffMs = 500;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private watchdogTimer: number | null = null;
  private lastMsgAt = 0;
  private readonly handlers: Handlers;
  private queue: unknown[] = [];
  private raf = 0;
  private bestRtt = Number.POSITIVE_INFINITY;

  constructor(handlers: Handlers) {
    this.handlers = handlers;
  }

  connect(): void {
    this.closedByUser = false;
    this.open();
  }

  close(): void {
    this.closedByUser = true;
    if (this.reconnectTimer != null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.pingTimer != null) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
    if (this.watchdogTimer != null) {
      window.clearInterval(this.watchdogTimer);
      this.watchdogTimer = null;
    }
    this.ws?.close();
    this.ws = null;
    this.setStatus("offline");
  }

  send(obj: unknown): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(obj));
    }
  }

  private setStatus(status: WsStatus): void {
    this.handlers.dispatch({ type: "WS_STATUS", status });
  }

  private open(): void {
    this.setStatus("reconectando");
    const ws = new WebSocket(wsUrl());
    this.ws = ws;

    ws.onopen = () => {
      this.backoffMs = 500;
      this.lastMsgAt = Date.now();
      this.setStatus("online");
      this.startPing();
      this.startWatchdog();
    };

    ws.onmessage = (ev) => {
      this.lastMsgAt = Date.now();
      const tOnMessage = performance.now();
      const visibilityAtRx =
        typeof document !== "undefined" ? document.visibilityState : "visible";
      let data: unknown;
      try {
        data = JSON.parse(String(ev.data));
      } catch {
        return;
      }
      this.queue.push({ data, tOnMessage, visibilityAtRx });
      if (!this.raf) {
        this.raf = requestAnimationFrame(() => this.flush());
      }
    };

    ws.onclose = () => {
      this.ws = null;
      if (this.closedByUser) {
        this.setStatus("offline");
        return;
      }
      this.setStatus("reconectando");
      this.scheduleReconnect();
    };

    ws.onerror = () => {
      ws.close();
    };
  }

  private scheduleReconnect(): void {
    const jitter = Math.random() * 200;
    const delay = Math.min(10_000, this.backoffMs) + jitter;
    this.backoffMs = Math.min(10_000, this.backoffMs * 2);
    this.reconnectTimer = window.setTimeout(() => this.open(), delay);
  }

  private startPing(): void {
    if (this.pingTimer != null) window.clearInterval(this.pingTimer);
    this.bestRtt = Number.POSITIVE_INFINITY;
    this.pingTimer = window.setInterval(() => {
      const t0 = Date.now();
      this.send({ type: "ping", t0 });
    }, 5000);
  }

  private startWatchdog(): void {
    if (this.watchdogTimer != null) window.clearInterval(this.watchdogTimer);
    this.watchdogTimer = window.setInterval(() => {
      if (Date.now() - this.lastMsgAt > 5000) {
        this.setStatus("offline");
      }
    }, 1000);
  }

  private flush(): void {
    this.raf = 0;
    const batch = this.queue;
    this.queue = [];
    for (const item of batch) {
      const { data, tOnMessage, visibilityAtRx } = item as {
        data: Record<string, unknown>;
        tOnMessage: number;
        visibilityAtRx: DocumentVisibilityState;
      };
      this.handleMessage(data, tOnMessage, visibilityAtRx);
    }
  }

  private handleMessage(
    data: Record<string, unknown>,
    tOnMessage: number,
    visibilityAtRx: DocumentVisibilityState,
  ): void {
    const type = data.type;
    if (type === "snapshot") {
      this.handlers.dispatch({
        type: "SNAPSHOT",
        msg: data as never,
      });
      return;
    }
    if (type === "evento") {
      this.handlers.dispatch({ type: "EVENTO", msg: data as never });
      this.maybeReportLatency(data, tOnMessage, visibilityAtRx);
      const acao = String(data.acao ?? "");
      if (/ATUADOR|COMANDO|RESET/.test(acao)) {
        void fetchState()
          .then((estado) => {
            this.handlers.dispatch({ type: "RESYNC_STATE", estado });
          })
          .catch(() => {
            /* próxima reconexão aplica snapshot */
          });
      }
      return;
    }
    if (type === "metricas") {
      this.handlers.dispatch({ type: "METRICAS", msg: data as never });
      return;
    }
    if (type === "telemetria") {
      this.handlers.dispatch({ type: "TELEMETRIA", msg: data as never });
      return;
    }
    if (type === "hb") {
      this.handlers.dispatch({ type: "HB", msg: data as never });
      return;
    }
    if (type === "pong") {
      const t0 = Number(data.t0);
      const serverTs = Number(data.server_ts_ms);
      const t3 = Date.now();
      const rtt = t3 - t0;
      if (rtt >= 0 && rtt < this.bestRtt) {
        this.bestRtt = rtt;
        const offset = (t0 + t3) / 2 - serverTs;
        this.handlers.dispatch({ type: "SET_CLOCK_OFFSET", offsetMs: offset });
      }
    }
  }

  private maybeReportLatency(
    data: Record<string, unknown>,
    tOnMessage: number,
    visibilityAtRx: DocumentVisibilityState,
  ): void {
    // Descarta se a aba estava oculta no onmessage (não filtra por valor alto).
    if (visibilityAtRx !== "visible") {
      return;
    }
    const alerta = data.alerta as { alerta_id?: string } | null;
    if (!alerta?.alerta_id) return;
    const tRx = data.t_rx_server_ms;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        const visibilityAtPaint =
          typeof document !== "undefined" ? document.visibilityState : "visible";
        // Descarta se a visibilidade mudou até a pintura.
        if (visibilityAtPaint !== visibilityAtRx) {
          return;
        }
        const tPaint = performance.now();
        const latUi = tPaint - tOnMessage;
        const offset = this.handlers.getClockOffset();
        const latE2e =
          typeof tRx === "number"
            ? Date.now() - offset - tRx
            : latUi;
        this.send({
          type: "lat_report",
          seq: data.seq,
          alerta_id: alerta.alerta_id,
          lat_ui_ms: latUi,
          lat_e2e_ms: latE2e,
        });
      });
    });
  }
}

export async function fetchState(): Promise<EstadoSnapshot> {
  const res = await fetch("/api/state");
  if (!res.ok) throw new Error(`GET /api/state ${res.status}`);
  return (await res.json()) as EstadoSnapshot;
}

export async function ackAlerta(alertaId: string): Promise<void> {
  const res = await fetch(`/api/alertas/${encodeURIComponent(alertaId)}/ack`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`ack ${res.status}`);
}

export async function postComandoAtuador(
  id_rele: number,
  comando: "ABRIR" | "FECHAR",
): Promise<void> {
  const res = await fetch("/api/comandos/atuador", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id_rele, comando }),
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
}

export async function postComandoMedicao(body: {
  idMU: number;
  parametro: string;
  valor: number;
}): Promise<void> {
  const res = await fetch("/api/comandos/medicao", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const parsed = (await res.json()) as { detail?: string };
      if (parsed.detail) detail = parsed.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
}
