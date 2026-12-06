import { useState } from "react";

import { AtuadoresPanel } from "@/components/AtuadoresPanel";
import { FiltragemPanel } from "@/components/FiltragemPanel";
import { MedicaoPanel } from "@/components/MedicaoPanel";
import { ParametroPanel } from "@/components/ParametroPanel";
import { ProtecaoPanel } from "@/components/ProtecaoPanel";

const ABAS = [
  { id: "medicao", rotulo: "Medição" },
  { id: "protecao", rotulo: "Proteção" },
  { id: "filtragem", rotulo: "Filtragem" },
  { id: "atuadores", rotulo: "Atuadores" },
  { id: "parametro", rotulo: "100/11" },
] as const;

type AbaId = (typeof ABAS)[number]["id"];

export function IntegracaoPanels() {
  const [aba, setAba] = useState<AbaId>("medicao");

  return (
    <div className="integracao">
      <div className="tab-bar" role="tablist" aria-label="Painéis de integração">
        {ABAS.map((a) => (
          <button
            key={a.id}
            type="button"
            role="tab"
            id={`tab-${a.id}`}
            aria-selected={aba === a.id}
            aria-controls="integracao-conteudo"
            className={aba === a.id ? "tab tab-ativa" : "tab"}
            onClick={() => setAba(a.id)}
          >
            {a.rotulo}
          </button>
        ))}
      </div>
      <div id="integracao-conteudo" role="tabpanel" aria-labelledby={`tab-${aba}`}>
        {aba === "medicao" ? <MedicaoPanel /> : null}
        {aba === "protecao" ? <ProtecaoPanel /> : null}
        {aba === "filtragem" ? <FiltragemPanel /> : null}
        {aba === "atuadores" ? <AtuadoresPanel /> : null}
        {aba === "parametro" ? <ParametroPanel /> : null}
      </div>
    </div>
  );
}
