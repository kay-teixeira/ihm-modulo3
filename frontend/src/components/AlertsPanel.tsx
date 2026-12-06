import { useStore } from "@/state/store";
import { formatLocal } from "@/utils/time";

export function AlertsPanel() {
  const { regionais, acknowledge, focusAlerta } = useStore();

  return (
    <section className="panel">
      <h2>Alarmes regionais</h2>
      <ul className="list">
        {regionais.length === 0 ? (
          <li>Nenhum alarme regional ativo.</li>
        ) : (
          regionais.map((a) => (
            <li key={a.alerta_id} className={a.reconhecido ? "dimmed" : undefined}>
              <strong>{a.alerta_id}</strong>
              <div>
                zona: {a.area_afetada ? a.area_afetada : "(sem área)"} ·{" "}
                {a.estado}
              </div>
              <div>
                {a.causa_raiz} · {a.qtd_consumidores_abertura} consumidores
                {a.estado === "NORMALIZADO" &&
                a.qtd_consumidores_restabelecimento != null
                  ? ` · restabelecimento: ${a.qtd_consumidores_restabelecimento} consumidores`
                  : null}
              </div>
              <div title={a.rx_abertura_iso}>{formatLocal(a.rx_abertura_iso)}</div>
              <div className="row-actions">
                <button
                  type="button"
                  onClick={() => void acknowledge(a.alerta_id)}
                  disabled={a.reconhecido}
                >
                  Reconhecer
                </button>
                <button
                  type="button"
                  onClick={() => focusAlerta(a.alerta_id)}
                  disabled={!a.poligono}
                >
                  Centralizar
                </button>
              </div>
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
