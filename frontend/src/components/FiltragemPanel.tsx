import { useStore } from "@/state/store";
import { formatLocal } from "@/utils/time";

export function FiltragemPanel() {
  const { state } = useStore();
  const f = state.filtragem_mod4 ?? null;
  const barras = f ? [...f.eventos_por_mu].sort((a, b) => a.idMU - b.idMU) : [];
  const maxQtd = Math.max(1, ...barras.map((b) => b.qtd));
  const larg = barras.length > 0 ? 200 / barras.length : 200;

  return (
    <section className="panel">
      <h2>Filtragem (Módulo 4 · 104/1)</h2>
      {!f ? (
        <div>Nenhum relatório 104/1 recebido ainda.</div>
      ) : (
        <>
          {f.sem_comunicacao ? (
            <div className="comm-indicator comm-lost" role="status">
              <span className="badge">SEM COMUNICAÇÃO</span> sem 104/1 — comunicação do Módulo 4
              ausente
            </div>
          ) : (
            <div className="comm-indicator" role="status">
              Comunicação do Módulo 4 ativa
            </div>
          )}
          <div>
            Total de eventos: <strong>{f.eventos_total}</strong>
          </div>
          <div title={f.rx_iso ?? undefined}>Último relatório: {formatLocal(f.rx_iso)}</div>
          {barras.length === 0 ? (
            <div>Nenhum evento por MU no último relatório.</div>
          ) : (
            <svg
              viewBox="0 0 200 90"
              className="chart-svg"
              role="img"
              aria-label="Eventos filtrados por MU"
            >
              <line x1="0" y1="70.5" x2="200" y2="70.5" stroke="#9aa3ab" strokeWidth="0.5" />
              {barras.map((b, i) => {
                const h = (b.qtd / maxQtd) * 50;
                const x = i * larg;
                const w = Math.max(1, larg * 0.7);
                return (
                  <g key={b.idMU}>
                    <rect
                      x={x + (larg - w) / 2}
                      y={70 - h}
                      width={w}
                      height={h}
                      fill="#546e7a"
                    />
                    <text x={x + larg / 2} y={66 - h} fontSize="7" textAnchor="middle">
                      {b.qtd}
                    </text>
                    <text x={x + larg / 2} y={82} fontSize="7" textAnchor="middle">
                      {b.idMU}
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
