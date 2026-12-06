import { useStore } from "@/state/store";
import { formatLocal } from "@/utils/time";

export function OscillationsPanel() {
  const { state, dispatch, oscilacoes, acknowledge } = useStore();
  const novos = oscilacoes.filter((o) => !o.reconhecido).length;

  return (
    <section className="panel">
      <h2>
        Oscilações de consumidor{" "}
        {novos > 0 ? <span className="badge">{novos}</span> : null}
      </h2>
      <div className="panel-toolbar">
        <label>
          Exibir fora de foco{" "}
          <input
            type="checkbox"
            checked={state.ui.exibirForaDeFoco}
            onChange={(e) =>
              dispatch({
                type: "SET_UI",
                patch: { exibirForaDeFoco: e.target.checked },
              })
            }
          />
        </label>
        <label>
          Zona{" "}
          <select
            value={state.ui.zonaOscilacao ?? ""}
            onChange={(e) =>
              dispatch({
                type: "SET_UI",
                patch: {
                  zonaOscilacao: e.target.value ? e.target.value : null,
                },
              })
            }
          >
            <option value="">Todas</option>
            <option value="ZONA_LESTE">ZONA_LESTE</option>
            <option value="ZONA_CENTRO">ZONA_CENTRO</option>
            <option value="ZONA_SUDOESTE">ZONA_SUDOESTE</option>
            <option value="ZONA_NORTE">ZONA_NORTE</option>
            <option value="ZONA_SUL">ZONA_SUL</option>
            <option value="ZONA_OESTE">ZONA_OESTE</option>
          </select>
        </label>
      </div>
      <ul className="list">
        {oscilacoes.length === 0 ? (
          <li>Nenhuma oscilação no filtro atual.</li>
        ) : (
          oscilacoes.map((o) => (
            <li key={o.alerta_id} className={o.reconhecido ? "dimmed" : undefined}>
              <strong>{o.alerta_id || `OSC-${o.id_consumidor}`}</strong>
              <div>consumidor {o.id_consumidor}</div>
              <div>
                {[
                  `zona: ${o.area_afetada ? o.area_afetada : "(fora das faixas)"}`,
                  `freq ${o.frequencia_quedas}`,
                  `ocorrências ${o.ocorrencias}`,
                  `id_alarme ${o.ultimo_id_alarme}`,
                ].join(" · ")}
              </div>
              <div>
                origem{" "}
                <span title={o.ts_src}>{formatLocal(o.ts_src)}</span>
                {" · "}
                rx <span title={o.rx_iso}>{formatLocal(o.rx_iso)}</span>
              </div>
              <div className="row-actions">
                <button
                  type="button"
                  onClick={() => void acknowledge(o.alerta_id)}
                  disabled={o.reconhecido}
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
