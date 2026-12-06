import { useStore } from "@/state/store";
import type { MedicaoMU } from "@/types/domain";
import { formatLocal } from "@/utils/time";

const FASES = ["A", "B", "C", "N"] as const;
const CORES: Record<string, string> = {
  A: "#c62828",
  B: "#1565c0",
  C: "#2e7d32",
};

type Leitura = { corrente: number | null; tensao: number | null };

function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function leitura(amostra: Record<string, unknown>, fase: string): Leitura | null {
  const raw = amostra[fase];
  if (raw === null || typeof raw !== "object") return null;
  const r = raw as Record<string, unknown>;
  const corrente = num(r.corrente);
  const tensao = num(r.tensao);
  if (corrente === null && tensao === null) return null;
  return { corrente, tensao };
}

function fmt(v: number | null, un: string): string {
  return v === null ? "—" : `${v.toFixed(1)} ${un}`;
}

function serie(janela: Array<Record<string, unknown>>, fase: string): Array<number | null> {
  return janela.map((a) => leitura(a, fase)?.corrente ?? null);
}

function CorrenteChart({ janela }: { janela: Array<Record<string, unknown>> }) {
  const fases = (["A", "B", "C"] as const)
    .map((f) => ({ fase: f, valores: serie(janela, f) }))
    .filter((s) => s.valores.some((v) => v !== null));
  if (fases.length === 0 || janela.length < 2) {
    return <div className="chart-empty">Sem amostras suficientes para o gráfico.</div>;
  }
  const todos = fases.flatMap((s) => s.valores.filter((v): v is number => v !== null));
  const min = Math.min(...todos, 0);
  const max = Math.max(...todos);
  const span = max - min || 1;
  const passo = 200 / (janela.length - 1);

  return (
    <svg
      viewBox="0 0 200 60"
      className="chart-svg"
      role="img"
      aria-label="Corrente RMS por fase na janela de amostras"
      preserveAspectRatio="none"
    >
      <line x1="0" y1="59.5" x2="200" y2="59.5" stroke="#9aa3ab" strokeWidth="0.5" />
      {fases.map(({ fase, valores }) => {
        const pontos = valores
          .map((v, i) =>
            v === null ? null : `${(i * passo).toFixed(1)},${(58 - ((v - min) / span) * 56).toFixed(1)}`,
          )
          .filter((p): p is string => p !== null)
          .join(" ");
        return (
          <polyline
            key={fase}
            points={pontos}
            fill="none"
            stroke={CORES[fase]}
            strokeWidth="1.2"
            vectorEffect="non-scaling-stroke"
          />
        );
      })}
    </svg>
  );
}

function MuCard({ mu }: { mu: MedicaoMU }) {
  const alt = mu.alteracao;
  return (
    <li className={alt ? "medicao-card medicao-alteracao" : "medicao-card"}>
      <div>
        <strong>MU {mu.idMU}</strong> · {mu.idAtivo}
      </div>
      <div title={mu.ultimo_rx_iso}>Último recebimento: {formatLocal(mu.ultimo_rx_iso)}</div>
      {alt ? (
        <div className="medicao-alteracao-msg">
          <span className="badge">ALTERAÇÃO</span> variável {alt.variavelDescrepante} · fase{" "}
          {alt.faseDescrepante}
        </div>
      ) : null}
      <table className="soe-table">
        <thead>
          <tr>
            <th>Fase</th>
            <th>Corrente</th>
            <th>Tensão</th>
          </tr>
        </thead>
        <tbody>
          {FASES.map((f) => {
            const l = leitura(mu.ultimo, f);
            if (!l) return null;
            return (
              <tr key={f}>
                <td>{f}</td>
                <td>{fmt(l.corrente, "A")}</td>
                <td>{fmt(l.tensao, "V")}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <CorrenteChart janela={mu.janela} />
      <div className="chart-legend">
        {(["A", "B", "C"] as const).map((f) => (
          <span key={f} style={{ color: CORES[f] }}>
            ━ {f}
          </span>
        ))}
      </div>
    </li>
  );
}

export function MedicaoPanel() {
  const { state } = useStore();
  const mus = Object.values(state.medicao_por_mu ?? {}).sort((a, b) => a.idMU - b.idMU);

  return (
    <details className="panel" open>
      <summary>
        <strong>Medição (Módulo 1)</strong> · {mus.length} MU
      </summary>
      <ul className="list">
        {mus.length === 0 ? (
          <li>Nenhuma medição 99/x recebida ainda.</li>
        ) : (
          mus.map((mu) => <MuCard key={mu.idMU} mu={mu} />)
        )}
      </ul>
    </details>
  );
}
