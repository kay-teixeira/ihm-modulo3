import { useState } from "react";

import { ConfirmModal } from "@/components/ConfirmModal";
import { useStore } from "@/state/store";
import type { AtuadorEstado, ComandoAtuadorInfo } from "@/types/domain";
import { postComandoAtuador } from "@/ws/client";

type Comando = "ABRIR" | "FECHAR";
type Alvo = { id_rele: number; comando: Comando };

function textoComando(rotulo: string, c: ComandoAtuadorInfo | null): string | null {
  return c ? `${rotulo}: ${c.comando} · ${c.estado}` : null;
}

function Unifilar({ reles }: { reles: AtuadorEstado[] }) {
  const passo = 70;
  const largura = Math.max(200, reles.length * passo + 20);
  return (
    <svg
      viewBox={`0 0 ${largura} 90`}
      className="chart-svg unifilar"
      role="img"
      aria-label="Diagrama unifilar mínimo dos relés"
    >
      <line x1="5" y1="12" x2={largura - 5} y2="12" stroke="#1f2930" strokeWidth="2" />
      {reles.map((r, i) => {
        const x = 35 + i * passo;
        const aberto = r.estado_atual === "ABERTO";
        const fechado = r.estado_atual === "FECHADO";
        const cor = r.falha_atuacao ? "#c62828" : "#1f2930";
        return (
          <g key={r.id_rele} stroke={cor} strokeWidth="1.5" fill="none">
            <line x1={x} y1="12" x2={x} y2="30" />
            <circle cx={x} cy="30" r="1.8" fill={cor} />
            {fechado ? <line x1={x} y1="30" x2={x} y2="50" /> : null}
            {aberto ? <line x1={x} y1="30" x2={x + 10} y2="46" /> : null}
            {!aberto && !fechado ? (
              <line x1={x} y1="30" x2={x} y2="50" strokeDasharray="2 2" />
            ) : null}
            <circle cx={x} cy="50" r="1.8" fill={cor} />
            <line x1={x} y1="50" x2={x} y2="62" />
            <text x={x} y="74" fontSize="8" textAnchor="middle" stroke="none" fill="#1f2930">
              Relé {r.id_rele}
            </text>
            {r.idMU != null ? (
              <text x={x} y="84" fontSize="7" textAnchor="middle" stroke="none" fill="#5b6770">
                MU {r.idMU}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

export function AtuadoresPanel() {
  const { state } = useStore();
  const [alvo, setAlvo] = useState<Alvo | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; texto: string } | null>(null);
  const reles = Object.values(state.atuadores ?? {}).sort((a, b) => a.id_rele - b.id_rele);

  async function confirmar() {
    if (!alvo) return;
    const { id_rele, comando } = alvo;
    setAlvo(null);
    try {
      await postComandoAtuador(id_rele, comando);
      setMsg({ ok: true, texto: `Comando ${comando} enviado ao relé ${id_rele}.` });
    } catch (e) {
      const detalhe = e instanceof Error ? e.message : "erro desconhecido";
      setMsg({ ok: false, texto: `Falha ao enviar ${comando} ao relé ${id_rele}: ${detalhe}` });
    }
  }

  return (
    <section className="panel">
      <h2>Atuadores (Módulo 6)</h2>
      {msg ? (
        <div role={msg.ok ? "status" : "alert"} className={msg.ok ? undefined : "msg-erro"}>
          {msg.texto}
        </div>
      ) : null}
      {reles.length > 0 ? <Unifilar reles={reles} /> : null}
      <ul className="list">
        {reles.length === 0 ? (
          <li>Nenhum atuador conhecido ainda.</li>
        ) : (
          reles.map((r) => (
            <li key={r.id_rele}>
              <strong>
                Relé {r.id_rele}
                {r.idMU != null ? ` · MU ${r.idMU}` : ""}
              </strong>
              <div>
                Estado: {r.estado_atual ?? "desconhecido"}
                {r.estado_comandado ? ` · comandado: ${r.estado_comandado}` : ""}
              </div>
              <div>
                {r.falha_atuacao ? <span className="badge">FALHA DE ATUAÇÃO</span> : null}{" "}
                {r.sem_comunicacao ? (
                  <span className="badge badge-warn">sem comunicação</span>
                ) : null}
              </div>
              {textoComando("Comando pendente", r.comando_pendente) ? (
                <div>{textoComando("Comando pendente", r.comando_pendente)}</div>
              ) : null}
              {textoComando("Último comando", r.ultimo_comando) ? (
                <div>{textoComando("Último comando", r.ultimo_comando)}</div>
              ) : null}
              <div className="row-actions">
                <button type="button" onClick={() => setAlvo({ id_rele: r.id_rele, comando: "ABRIR" })}>
                  Abrir
                </button>
                <button type="button" onClick={() => setAlvo({ id_rele: r.id_rele, comando: "FECHAR" })}>
                  Fechar
                </button>
              </div>
            </li>
          ))
        )}
      </ul>
      <ConfirmModal
        open={alvo !== null}
        title={alvo ? `Confirmar ${alvo.comando} — relé ${alvo.id_rele}` : "Confirmar comando"}
        message={
          alvo
            ? `Deseja enviar o comando ${alvo.comando} ao relé ${alvo.id_rele}? O comando é emitido para uma rede de proteção.`
            : ""
        }
        warningExtra={
          alvo?.comando === "FECHAR"
            ? "Fechar sobre uma falta é mais grave que abrir."
            : undefined
        }
        confirmLabel={alvo?.comando === "FECHAR" ? "Fechar relé" : "Abrir relé"}
        cancelLabel="Cancelar"
        onConfirm={() => void confirmar()}
        onCancel={() => setAlvo(null)}
      />
    </section>
  );
}
