import { useMemo } from "react";

import { useStore } from "@/state/store";
import { formatLocal } from "@/utils/time";

export function SoePanel() {
  const { state, dispatch, soe } = useStore();

  const filtered = useMemo(() => {
    const texto = state.ui.soeTexto.trim().toLowerCase();
    return soe.filter((s) => {
      if (state.ui.soeStatus && s.status !== state.ui.soeStatus) return false;
      if (state.ui.soeUri && s.uri !== state.ui.soeUri) return false;
      if (state.ui.soeZona && s.area_afetada !== state.ui.soeZona) return false;
      if (texto) {
        const blob = `${s.mensagem} ${s.motivo} ${s.alerta_id ?? ""}`.toLowerCase();
        if (!blob.includes(texto)) return false;
      }
      return true;
    });
  }, [soe, state.ui]);

  return (
    <section className="panel" style={{ minHeight: 0 }}>
      <h2>SOE</h2>
      <div className="panel-toolbar">
        <select
          value={state.ui.soeStatus ?? ""}
          onChange={(e) =>
            dispatch({
              type: "SET_UI",
              patch: { soeStatus: e.target.value || null },
            })
          }
        >
          <option value="">Status</option>
          <option value="PROCESSADO">PROCESSADO</option>
          <option value="DUPLICADO_DESCARTADO">DUPLICADO_DESCARTADO</option>
          <option value="INVALIDO">INVALIDO</option>
          <option value="IGNORADO">IGNORADO</option>
        </select>
        <select
          value={state.ui.soeUri ?? ""}
          onChange={(e) =>
            dispatch({
              type: "SET_UI",
              patch: { soeUri: e.target.value || null },
            })
          }
        >
          <option value="">URI</option>
          <option value="105/1">105/1</option>
          <option value="105/2">105/2</option>
        </select>
        <select
          value={state.ui.soeZona ?? ""}
          onChange={(e) =>
            dispatch({
              type: "SET_UI",
              patch: { soeZona: e.target.value || null },
            })
          }
        >
          <option value="">Zona</option>
          <option value="ZONA_LESTE">ZONA_LESTE</option>
          <option value="ZONA_SUL">ZONA_SUL</option>
          <option value="ZONA_SUDOESTE">ZONA_SUDOESTE</option>
        </select>
        <input
          type="search"
          placeholder="Texto"
          value={state.ui.soeTexto}
          onChange={(e) =>
            dispatch({ type: "SET_UI", patch: { soeTexto: e.target.value } })
          }
        />
      </div>
      <table className="soe-table">
        <thead>
          <tr>
            <th>rx</th>
            <th>URI</th>
            <th>status</th>
            <th>motivo</th>
            <th>mensagem</th>
          </tr>
        </thead>
        <tbody>
          {filtered.slice(0, 500).map((s) => (
            <tr key={s.soe_id} className={`soe-${s.status}`}>
              <td title={s.rx_iso}>{formatLocal(s.rx_iso)}</td>
              <td>{s.uri}</td>
              <td>{s.status}</td>
              <td>{s.motivo}</td>
              <td>{s.mensagem}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
