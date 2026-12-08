import { useEffect, useRef, useState } from "react";
import { useStore } from "@/state/store";
import {
  amostraDeFiltragem,
  anexarAmostra,
  serieTaxaJanela,
  taxaEventosPorSegundo,
  taxaPorMu,
  type RelatorioAmostra,
  type TaxaResultado,
} from "@/utils/filtragemTaxa";
import { formatLocal } from "@/utils/time";

const HIST_MAX = 120;
const JANELA_MS = 60_000;

function ageSeconds(iso: string | null | undefined, nowMs: number): number | null {
  if (!iso) return null;
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return null;
  return Math.max(0, Math.floor((nowMs - t) / 1000));
}

function TaxaLineChart({
  pontos,
  frozen,
  t0,
  t1,
}: {
  pontos: Array<{ tMs: number; taxa: number }>;
  frozen: boolean;
  /** Início e fim da janela (ms): o eixo X sempre cobre os últimos 60 s. */
  t0: number;
  t1: number;
}) {
  const w = 400;
  const h = 160;
  const padL = 54;
  const padR = 12;
  const padT = 16;
  const padB = 28;
  const innerW = w - padL - padR;
  const innerH = h - padT - padB;
  const fs = 12;
  const cls = frozen ? "filtragem-line-chart filtragem-frozen" : "filtragem-line-chart";

  if (pontos.length === 0) {
    return (
      <svg
        viewBox={`0 0 ${w} ${h}`}
        className={cls}
        width="100%"
        role="img"
        aria-label="Taxa de eventos nos últimos 60 s"
      >
        <text x={w / 2} y={h / 2} textAnchor="middle" fontSize={fs} fill="#5b6770">
          Sem amostras de taxa ainda
        </text>
      </svg>
    );
  }

  const span = Math.max(t1 - t0, 1);
  const maxTaxa = Math.max(1, ...pontos.map((p) => p.taxa));
  const xOf = (t: number) => padL + ((t - t0) / span) * innerW;
  const yOf = (v: number) => padT + innerH - (v / maxTaxa) * innerH;
  const d = pontos
    .map((p, i) => `${i === 0 ? "M" : "L"}${xOf(p.tMs).toFixed(1)},${yOf(p.taxa).toFixed(1)}`)
    .join(" ");

  return (
    <svg
      viewBox={`0 0 ${w} ${h}`}
      className={cls}
      width="100%"
      role="img"
      aria-label="Taxa de eventos filtrados nos últimos 60 segundos"
    >
      <line x1={padL} y1={padT} x2={padL} y2={padT + innerH} stroke="#9aa3ab" strokeWidth="1" />
      <line
        x1={padL}
        y1={padT + innerH}
        x2={padL + innerW}
        y2={padT + innerH}
        stroke="#9aa3ab"
        strokeWidth="1"
      />
      <text x={padL - 6} y={padT + fs} fontSize={fs} fill="#5b6770" textAnchor="end">
        {maxTaxa.toFixed(1)}
      </text>
      <text x={padL - 6} y={padT + innerH} fontSize={fs} fill="#5b6770" textAnchor="end">
        0
      </text>
      <text
        x={10}
        y={padT + innerH / 2}
        fontSize={fs}
        fill="#5b6770"
        textAnchor="middle"
        transform={`rotate(-90 10 ${padT + innerH / 2})`}
      >
        eventos/s
      </text>
      <text x={padL} y={h - 6} fontSize={fs} fill="#5b6770">
        −60 s
      </text>
      <text x={padL + innerW} y={h - 6} fontSize={fs} fill="#5b6770" textAnchor="end">
        agora
      </text>
      <path d={d} fill="none" stroke="#455a64" strokeWidth="2" />
    </svg>
  );
}

export function FiltragemPanel() {
  const { state } = useStore();
  const f = state.filtragem_mod4 ?? null;

  // Histórico local de amostras (fora do reducer).
  const histRef = useRef<RelatorioAmostra[]>([]);
  const [, setTick] = useState(0);
  const [nowMs, setNowMs] = useState(() => Date.now());

  // Relógio de 1 s para "sem 104/1 há N s" e para deslizar a janela do gráfico.
  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  // Cada relatório novo entra no histórico. Repetidos e fora de ordem são ignorados;
  // reinício do contador e silêncio longo viram "quebra" (sem calcular taxa nesse passo).
  useEffect(() => {
    if (!f || f.sem_comunicacao) return;
    const amostra = amostraDeFiltragem(f);
    if (!amostra) return;
    const novo = anexarAmostra(histRef.current, amostra, HIST_MAX);
    if (novo !== histRef.current) {
      histRef.current = novo;
      setTick((n) => n + 1);
    }
  }, [f]);

  const semComm = Boolean(f?.sem_comunicacao);
  const hist = histRef.current;
  const ultima = hist[hist.length - 1] ?? null;
  const penultima = hist.length >= 2 ? (hist[hist.length - 2] as RelatorioAmostra) : null;

  const taxaRes: TaxaResultado =
    ultima && penultima
      ? taxaEventosPorSegundo(penultima, ultima)
      : { ok: false, motivo: "sem_anterior" };

  // Sem comunicação não há taxa "atual": mostra "—" e congela o gráfico.
  const taxaAtual = !semComm && taxaRes.ok ? taxaRes.taxa : null;
  const dtSec = taxaRes.ok ? taxaRes.dtSec : 0;
  const taxasMu =
    ultima && penultima && dtSec > 0 ? taxaPorMu(penultima.porMu, ultima.porMu, dtSec) : [];

  // Com comunicação, a janela desliza com o relógio; sem comunicação, congela na última amostra.
  const refMs = semComm && ultima ? ultima.rxMs : nowMs;
  const pontos = serieTaxaJanela(hist, JANELA_MS, refMs);
  const idade = ageSeconds(f?.rx_iso, nowMs);
  const maxTaxaMu = Math.max(0.001, ...taxasMu.map((t) => t.taxa));

  return (
    <section className="panel">
      <h2>Filtragem (Módulo 4 · 104/1)</h2>
      {!f ? (
        <div>Nenhum relatório 104/1 recebido ainda.</div>
      ) : (
        <>
          {semComm ? (
            <div className="comm-indicator comm-lost" role="status">
              <span className="badge">SEM COMUNICAÇÃO</span> sem 104/1 há{" "}
              {idade != null ? `${idade} s` : "—"}
            </div>
          ) : (
            <div className="comm-indicator" role="status">
              Comunicação do Módulo 4 ativa
            </div>
          )}

          <div className="filtragem-kpi">
            <div className="filtragem-kpi-rate">
              <span className="filtragem-kpi-value">
                {taxaAtual != null ? taxaAtual.toFixed(1) : "—"}
              </span>
              <span className="filtragem-kpi-unit">eventos/s</span>
            </div>
            <div className="filtragem-kpi-total">
              Total acumulado: <strong>{f.eventos_total}</strong>
            </div>
          </div>
          <div title={f.rx_iso ?? undefined}>Último relatório: {formatLocal(f.rx_iso)}</div>

          <TaxaLineChart
            pontos={pontos}
            frozen={semComm}
            t0={refMs - JANELA_MS}
            t1={refMs}
          />

          <h3 className="painel-secao-titulo">Taxa por MU</h3>
          {taxasMu.length === 0 ? (
            <div className="hint">Sem taxa por MU ainda (aguardando 2º relatório válido).</div>
          ) : taxasMu.length === 1 ? (
            <p style={{ fontSize: "12px" }}>
              MU {taxasMu[0]?.idMU}: <strong>{taxasMu[0]?.taxa.toFixed(1)} eventos/s</strong>
            </p>
          ) : (
            <svg
              viewBox="0 0 400 120"
              className={semComm ? "filtragem-mu-chart filtragem-frozen" : "filtragem-mu-chart"}
              width="100%"
              role="img"
              aria-label="Taxa de eventos por MU"
            >
              <line x1="0" y1="90" x2="400" y2="90" stroke="#9aa3ab" strokeWidth="1" />
              {taxasMu.map((b, i) => {
                const larg = 400 / taxasMu.length;
                const hBar = (b.taxa / maxTaxaMu) * 70;
                const x = i * larg;
                const wBar = Math.max(2, larg * 0.65);
                return (
                  <g key={b.idMU}>
                    <rect
                      x={x + (larg - wBar) / 2}
                      y={90 - hBar}
                      width={wBar}
                      height={hBar}
                      fill="#546e7a"
                    />
                    <text
                      x={x + larg / 2}
                      y={84 - hBar}
                      fontSize="12"
                      textAnchor="middle"
                      fill="#1f2930"
                    >
                      {b.taxa.toFixed(1)}
                    </text>
                    <text x={x + larg / 2} y={108} fontSize="12" textAnchor="middle" fill="#5b6770">
                      MU {b.idMU}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
        </>
      )}
    </section>
  );
}