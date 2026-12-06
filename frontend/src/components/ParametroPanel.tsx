import { useEffect, useState, type FormEvent } from "react";

import { postComandoMedicao } from "@/ws/client";

type Msg = { ok: boolean; texto: string };

export function ParametroPanel() {
  const [idMU, setIdMU] = useState("1");
  const [parametro, setParametro] = useState("");
  const [valor, setValor] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [msg, setMsg] = useState<Msg | null>(null);

  useEffect(() => {
    if (!msg) return;
    const t = window.setTimeout(() => setMsg(null), 5000);
    return () => window.clearTimeout(t);
  }, [msg]);

  async function enviar(ev: FormEvent) {
    ev.preventDefault();
    const mu = Number(idMU);
    const val = Number(valor);
    const nome = parametro.trim();
    if (!Number.isInteger(mu) || mu < 1) {
      setMsg({ ok: false, texto: "idMU deve ser um inteiro maior ou igual a 1." });
      return;
    }
    if (nome.length === 0 || nome.length > 64) {
      setMsg({ ok: false, texto: "O parâmetro deve ter de 1 a 64 caracteres." });
      return;
    }
    if (valor.trim() === "" || !Number.isFinite(val)) {
      setMsg({ ok: false, texto: "O valor deve ser um número finito." });
      return;
    }
    setEnviando(true);
    try {
      await postComandoMedicao({ idMU: mu, parametro: nome, valor: val });
      setMsg({ ok: true, texto: "Parâmetro enviado ao Módulo 1 (sem confirmação automática)." });
    } catch (e) {
      const detalhe = e instanceof Error ? e.message : "erro desconhecido";
      setMsg({ ok: false, texto: `Falha ao enviar o parâmetro: ${detalhe}` });
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="panel">
      <h2>Parametrização (100/11)</h2>
      <p className="hint">formato provisório</p>
      <form className="param-form" onSubmit={(ev) => void enviar(ev)}>
        <label>
          idMU
          <input
            type="number"
            min={1}
            step={1}
            value={idMU}
            onChange={(e) => setIdMU(e.target.value)}
            required
          />
        </label>
        <label>
          parametro
          <input
            type="text"
            maxLength={64}
            value={parametro}
            onChange={(e) => setParametro(e.target.value)}
            required
          />
        </label>
        <label>
          valor
          <input
            type="number"
            step="any"
            value={valor}
            onChange={(e) => setValor(e.target.value)}
            required
          />
        </label>
        <div className="row-actions">
          <button type="submit" disabled={enviando}>
            Enviar
          </button>
        </div>
      </form>
      {msg ? (
        <div role={msg.ok ? "status" : "alert"} className={msg.ok ? undefined : "msg-erro"}>
          {msg.texto}
        </div>
      ) : null}
    </section>
  );
}
