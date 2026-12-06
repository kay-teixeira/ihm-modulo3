import type {
  Alerta,
  AlertaOscilacao,
  AlertaProtecao,
  AlertaRegional,
} from "@/types/domain";
import { isOscilacao, isProtecao, isRegional } from "@/types/domain";

/** Alertas que a camada do mapa pode receber — só REGIONAL (nunca 1/2/4/6). */
export function alertasParaCamadaMapa(
  alertas: readonly Alerta[],
  opts: { exibirNormalizados: boolean },
): AlertaRegional[] {
  return alertas.filter(isRegional).filter((a) => {
    if (!a.visivel_no_mapa) return false;
    if (a.estado === "ATIVO") return true;
    return opts.exibirNormalizados && a.estado === "NORMALIZADO";
  });
}

export function alertasProtecaoPainel(
  alertas: readonly Alerta[],
): AlertaProtecao[] {
  return alertas
    .filter(isProtecao)
    .sort((a, b) => Number(a.reconhecido) - Number(b.reconhecido));
}

export function alertasRegionaisPainel(
  alertas: readonly Alerta[],
  opts: { exibirForaDeFoco: boolean } = { exibirForaDeFoco: false },
): AlertaRegional[] {
  return alertas
    .filter(isRegional)
    .filter((a) => a.estado === "ATIVO" || a.reconhecido === false)
    .filter((a) => opts.exibirForaDeFoco || !a.fora_de_foco)
    .sort((a, b) => Number(a.reconhecido) - Number(b.reconhecido));
}

export function alertasOscilacaoPainel(
  alertas: readonly Alerta[],
  opts: { exibirForaDeFoco: boolean; zonaFiltro: string | null },
): AlertaOscilacao[] {
  const list = alertas.filter(isOscilacao).filter((a) => {
    if (!opts.exibirForaDeFoco && a.fora_de_foco) return false;
    if (opts.zonaFiltro && a.area_afetada !== opts.zonaFiltro) return false;
    return true;
  });
  const ativos = list.filter((a) => !a.reconhecido);
  const reconhecidos = list.filter((a) => a.reconhecido);
  return [...ativos, ...reconhecidos];
}
