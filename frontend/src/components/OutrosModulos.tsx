import { useStore } from "@/state/store";
import { formatLocal } from "@/utils/time";

function payloadText(payload: unknown): string {
  if (typeof payload === "string") return payload;
  try {
    return JSON.stringify(payload ?? {});
  } catch {
    return String(payload);
  }
}

export function OutrosModulos() {
  const { state } = useStore();
  const entries = Object.entries(state.outros_modulos);

  return (
    <footer className="footer">
      <strong>Outros módulos</strong>
      {entries.length === 0 ? (
        <div>Nenhum pacote de URIs genéricas ainda.</div>
      ) : (
        <ul className="list compact">
          {entries.map(([uri, info]) => {
            const full = payloadText(info.ultimo_payload);
            const short = full.length > 60 ? `${full.slice(0, 60)}…` : full;
            return (
              <li key={uri} className="outros-line">
                <span className="outros-uri">{uri}</span>
                <span>
                  count={info.count} · {info.taxa_pps.toFixed(1)} pps ·{" "}
                  {formatLocal(info.ultimo_rx_iso)}
                </span>
                <span className="outros-payload" title={full}>
                  {short}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </footer>
  );
}
