import { useEffect, useState } from "react";

import { useStore } from "@/state/store";
import { listSoe } from "@/state/reducer";
import { ageSeconds, formatClock } from "@/utils/time";

function num(m: Record<string, unknown>, key: string): number {
  const v = m[key];
  return typeof v === "number" ? v : 0;
}

function p95(m: Record<string, unknown>, key: string): number | null {
  const bag = m[key];
  if (bag && typeof bag === "object" && "p95" in bag) {
    const v = (bag as { p95?: unknown }).p95;
    return typeof v === "number" ? v : null;
  }
  return null;
}

function latest105FromSoe(state: ReturnType<typeof useStore>["state"]): {
  ageMs: number | null;
  latProcMs: number | null;
} {
  for (const s of listSoe(state)) {
    if (s.uri !== "105/1" && s.uri !== "105/2") continue;
    const ageMs = Date.parse(s.rx_iso);
    return {
      ageMs: Number.isNaN(ageMs) ? null : ageMs,
      latProcMs: typeof s.lat_proc_ms === "number" ? s.lat_proc_ms : null,
    };
  }
  return { ageMs: null, latProcMs: null };
}

export function StatusBar() {
  const { state, dispatch } = useStore();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const m = state.metricas;
  const wsClass = `ws-${state.wsStatus}`;
  const wsLabel =
    state.wsStatus === "online"
      ? "Online"
      : state.wsStatus === "reconectando"
        ? "Reconectando"
        : "Offline";

  const fromSoe = latest105FromSoe(state);
  const latProc =
    state.lastLatProcMs != null
      ? state.lastLatProcMs
      : fromSoe.latProcMs != null
        ? fromSoe.latProcMs
        : p95(m, "lat_proc_ms");
  const last105Ms = state.last105AgeMs ?? fromSoe.ageMs;
  const last105 = ageSeconds(last105Ms, now.getTime());

  return (
    <header className="status-bar">
      <span title="Horário local (America/Sao_Paulo)">{formatClock(now)}</span>
      <span className={wsClass}>WS: {wsLabel}</span>
      <span>pacotes/s: {num(m, "pacotes_por_s").toFixed(1)}</span>
      <span>
        rx {num(m, "rx_total")} / proc {num(m, "processados")} / dup{" "}
        {num(m, "duplicados_descartados")} / inv {num(m, "invalidos")}
      </span>
      <span>
        lat proc: {latProc != null ? latProc.toFixed(1) : "—"} ms (p95{" "}
        {p95(m, "lat_proc_ms")?.toFixed(1) ?? "—"})
      </span>
      <span>lat UI p95: {p95(m, "lat_ui_ms")?.toFixed(1) ?? "—"} ms</span>
      <span>último 105/x há {last105}</span>
      <label>
        Contornos nominais{" "}
        <input
          type="checkbox"
          checked={state.ui.mostrarContornos}
          onChange={(e) =>
            dispatch({
              type: "SET_UI",
              patch: { mostrarContornos: e.target.checked },
            })
          }
        />
      </label>
      <label>
        Exibir normalizados{" "}
        <input
          type="checkbox"
          checked={state.ui.exibirNormalizados}
          onChange={(e) =>
            dispatch({
              type: "SET_UI",
              patch: { exibirNormalizados: e.target.checked },
            })
          }
        />
      </label>
    </header>
  );
}
