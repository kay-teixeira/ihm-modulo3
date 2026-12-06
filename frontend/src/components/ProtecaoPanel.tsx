import { useState } from "react";

import { listAlertas } from "@/state/reducer";
import { useStore } from "@/state/store";
import { isProtecao } from "@/types/domain";
import { formatLocal } from "@/utils/time";

export function ProtecaoPanel() {
  const { state, acknowledge } = useStore();
  const [erro, setErro] = useState<string | null>(null);
  const alertas = listAlertas(state).filter(isProtecao);

  async function reconhecer(id: string) {
    setErro(null);
    try {
      await acknowledge(id);
    } catch {
      setErro("Falha ao reconhecer o alerta de proteção.");
    }
  }

  return (
    <section className="panel">
      <h2>Proteção (102/1)</h2>
      {erro ? <div role="alert">{erro}</div> : null}
      <ul className="list">
        {alertas.length === 0 ? (
          <li>Nenhum alerta de proteção.</li>
        ) : (
          alertas.map((a) => (
            <li key={a.alerta_id} className={a.reconhecido ? "dimmed" : undefined}>
              <strong>MU {a.idMU}</strong>
              <div>
                {a.tipo_falha} · {a.status_evento} · repetições: {a.repeticoes}
              </div>
              <div>
                <span className={a.estado === "ATIVO" ? "badge" : undefined}>{a.estado}</span>
              </div>
              <div title={a.rx_inicio_iso ?? undefined}>
                Início: {formatLocal(a.rx_inicio_iso)}
              </div>
              <div title={a.rx_fim_iso ?? undefined}>Fim: {formatLocal(a.rx_fim_iso)}</div>
              <div className="row-actions">
                <button
                  type="button"
                  onClick={() => void reconhecer(a.alerta_id)}
                  disabled={a.reconhecido}
                >
                  Reconhecer
                </button>
              </div>
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
