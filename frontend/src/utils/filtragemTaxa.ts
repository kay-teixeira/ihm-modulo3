/**
 * Taxa de eventos do Módulo 4 (104/1).
 * O 104/1 traz contadores ACUMULADOS; aqui eles viram eventos/s (Δ contador ÷ Δ tempo).
 * Funções puras, sem React.
 */

export interface RelatorioAmostra {
  /** Horário de recebimento do relatório (ms desde 1970), vindo de rx_iso. */
  rxMs: number;
  eventos_total: number;
  /** Contador acumulado por MU: { idMU: qtd }. */
  porMu: Record<number, number>;
  /**
   * Marca uma "quebra" entre esta amostra e a anterior: o contador reiniciou
   * ou ficou muito tempo sem relatório. Nessa transição não se calcula taxa.
   */
  quebra?: "reinicio" | "lacuna";
}

export type TaxaResultado =
  | { ok: true; taxa: number; dtSec: number }
  | {
      ok: false;
      motivo: "sem_anterior" | "intervalo_zero" | "reinicio" | "lacuna";
    };

export interface MuTaxa {
  idMU: number;
  taxa: number;
}

export interface FiltragemLike {
  eventos_total: number;
  eventos_por_mu: Array<{ idMU: number; qtd: number }>;
  rx_iso?: string | null;
}

/** Silêncio maior que isto (ms) entre dois relatórios vira "lacuna". */
export const LACUNA_MS = 5_000;

/** O total acumulado diminuiu: o contador do Módulo 4 foi reiniciado. */
export function houveReinicio(
  anterior: { eventos_total: number },
  atual: { eventos_total: number },
): boolean {
  return atual.eventos_total < anterior.eventos_total;
}

/** Converte o estado `filtragem_mod4` em uma amostra. Devolve null se rx_iso for inválido. */
export function amostraDeFiltragem(f: FiltragemLike): RelatorioAmostra | null {
  if (!f.rx_iso) return null;
  const rxMs = Date.parse(f.rx_iso);
  if (Number.isNaN(rxMs)) return null;
  const porMu: Record<number, number> = {};
  for (const item of f.eventos_por_mu) porMu[item.idMU] = item.qtd;
  return { rxMs, eventos_total: f.eventos_total, porMu };
}

function semQuebra(a: RelatorioAmostra): RelatorioAmostra {
  const copia: RelatorioAmostra = { ...a };
  delete copia.quebra;
  return copia;
}

/**
 * Acrescenta uma amostra ao histórico (no máximo `max`).
 * - Mesmo horário da última, ou mais antigo: ignorada (relatório repetido ou fora de ordem).
 * - Total menor que o da última: o histórico é MANTIDO e a nova amostra vira a nova
 *   referência, marcada como `quebra: "reinicio"` (não se calcula taxa nesse passo;
 *   no relatório seguinte a taxa volta ao normal).
 * - Silêncio longo: marcada como `quebra: "lacuna"`.
 */
export function anexarAmostra(
  hist: RelatorioAmostra[],
  nova: RelatorioAmostra,
  max = 120,
): RelatorioAmostra[] {
  const ultima = hist[hist.length - 1];
  if (ultima === undefined) return [semQuebra(nova)];
  if (nova.rxMs <= ultima.rxMs) return hist;

  let quebra: RelatorioAmostra["quebra"];
  if (houveReinicio(ultima, nova)) quebra = "reinicio";
  else if (nova.rxMs - ultima.rxMs > LACUNA_MS) quebra = "lacuna";

  const amostra: RelatorioAmostra = quebra ? { ...nova, quebra } : semQuebra(nova);
  const prox = [...hist, amostra];
  return prox.length > max ? prox.slice(prox.length - max) : prox;
}

/** Eventos por segundo entre duas amostras consecutivas. */
export function taxaEventosPorSegundo(
  anterior: Pick<RelatorioAmostra, "rxMs" | "eventos_total">,
  atual: Pick<RelatorioAmostra, "rxMs" | "eventos_total" | "quebra">,
): TaxaResultado {
  if (atual.quebra) return { ok: false, motivo: atual.quebra };
  if (houveReinicio(anterior, atual)) return { ok: false, motivo: "reinicio" };
  const dtSec = (atual.rxMs - anterior.rxMs) / 1000;
  if (dtSec <= 0) return { ok: false, motivo: "intervalo_zero" };
  return {
    ok: true,
    taxa: (atual.eventos_total - anterior.eventos_total) / dtSec,
    dtSec,
  };
}

/**
 * Taxa por MU. Uma MU nova (ou cujo contador reiniciou) entra com Δ = qtd atual.
 * Resultado ordenado por idMU. Intervalo ≤ 0 devolve lista vazia.
 */
export function taxaPorMu(
  anterior: Record<number, number>,
  atual: Record<number, number>,
  dtSec: number,
): MuTaxa[] {
  if (!(dtSec > 0)) return [];
  return Object.keys(atual)
    .map(Number)
    .sort((a, b) => a - b)
    .map((idMU) => {
      const agora = atual[idMU] as number;
      const antes = anterior[idMU];
      const delta = antes === undefined || agora < antes ? agora : agora - antes;
      return { idMU, taxa: delta / dtSec };
    });
}

/**
 * Série de pontos { tMs, taxa } para o gráfico: um ponto por par de amostras
 * consecutivas, só dentro da janela [refMs - janelaMs, refMs]. Pares com quebra
 * (reinício/lacuna) não geram ponto.
 */
export function serieTaxaJanela(
  hist: RelatorioAmostra[],
  janelaMs: number,
  refMs: number,
): Array<{ tMs: number; taxa: number }> {
  const out: Array<{ tMs: number; taxa: number }> = [];
  for (let i = 1; i < hist.length; i++) {
    const a = hist[i - 1] as RelatorioAmostra;
    const b = hist[i] as RelatorioAmostra;
    if (b.rxMs < refMs - janelaMs || b.rxMs > refMs) continue;
    const r = taxaEventosPorSegundo(a, b);
    if (r.ok) out.push({ tMs: b.rxMs, taxa: r.taxa });
  }
  return out;
}