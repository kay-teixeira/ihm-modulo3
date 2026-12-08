import { describe, expect, it } from "vitest";
import {
  amostraDeFiltragem,
  anexarAmostra,
  houveReinicio,
  serieTaxaJanela,
  taxaEventosPorSegundo,
  taxaPorMu,
  type RelatorioAmostra,
} from "@/utils/filtragemTaxa";

const am = (rxMs: number, total: number, porMu: Record<number, number> = {}): RelatorioAmostra => ({
  rxMs,
  eventos_total: total,
  porMu,
});

describe("taxaEventosPorSegundo", () => {
  it("calcula Δtotal / Δt", () => {
    const r = taxaEventosPorSegundo(
      { rxMs: 1_000, eventos_total: 100 },
      { rxMs: 3_000, eventos_total: 140 },
    );
    expect(r).toEqual({ ok: true, taxa: 20, dtSec: 2 });
  });

  it("reinício do contador: sem taxa negativa", () => {
    expect(houveReinicio({ eventos_total: 500 }, { eventos_total: 10 })).toBe(true);
    expect(
      taxaEventosPorSegundo(
        { rxMs: 1_000, eventos_total: 500 },
        { rxMs: 2_000, eventos_total: 10 },
      ),
    ).toEqual({ ok: false, motivo: "reinicio" });
  });

  it("intervalo zero retorna motivo intervalo_zero", () => {
    expect(
      taxaEventosPorSegundo(
        { rxMs: 5_000, eventos_total: 10 },
        { rxMs: 5_000, eventos_total: 20 },
      ),
    ).toEqual({ ok: false, motivo: "intervalo_zero" });
  });

  it("amostra marcada com quebra não gera taxa", () => {
    expect(
      taxaEventosPorSegundo(
        { rxMs: 1_000, eventos_total: 10 },
        { rxMs: 2_000, eventos_total: 20, quebra: "lacuna" },
      ),
    ).toEqual({ ok: false, motivo: "lacuna" });
  });
});

describe("taxaPorMu", () => {
  it("MU nova entra com Δ = qtd atual", () => {
    expect(taxaPorMu({ 1: 100 }, { 1: 110, 2: 5 }, 2)).toEqual([
      { idMU: 1, taxa: 5 },
      { idMU: 2, taxa: 2.5 },
    ]);
  });

  it("contador de uma MU que reiniciou não gera taxa negativa", () => {
    expect(taxaPorMu({ 1: 500 }, { 1: 10 }, 2)).toEqual([{ idMU: 1, taxa: 5 }]);
  });

  it("intervalo zero → lista vazia", () => {
    expect(taxaPorMu({ 1: 1 }, { 1: 2 }, 0)).toEqual([]);
  });
});

describe("anexarAmostra", () => {
  it("primeira amostra entra sem quebra", () => {
    expect(anexarAmostra([], am(1_000, 10))).toEqual([am(1_000, 10)]);
  });

  it("amostra repetida (mesmo rxMs) não entra", () => {
    const h = anexarAmostra([], am(1_000, 10));
    const h2 = anexarAmostra(h, am(1_000, 10));
    expect(h2).toBe(h);
    expect(h2).toHaveLength(1);
  });

  it("amostra mais antiga que a última é ignorada", () => {
    const h = anexarAmostra([], am(5_000, 10));
    expect(anexarAmostra(h, am(4_000, 9))).toBe(h);
  });

  it("reinício: a amostra nova é mantida como nova referência, marcada com quebra", () => {
    let h = anexarAmostra([], am(1_000, 100));
    h = anexarAmostra(h, am(1_500, 110));
    h = anexarAmostra(h, am(2_000, 5)); // contador zerou
    expect(h).toHaveLength(3);
    expect(h[2]?.quebra).toBe("reinicio");
    expect(h[2]?.eventos_total).toBe(5);
  });

  it("depois do reinício a taxa volta ao normal sem esperar passar do total antigo", () => {
    let h = anexarAmostra([], am(1_000, 5_000));
    h = anexarAmostra(h, am(1_500, 5_010));
    h = anexarAmostra(h, am(2_000, 0)); // reinício
    h = anexarAmostra(h, am(2_500, 10));
    h = anexarAmostra(h, am(3_000, 20));
    const a = h[h.length - 2] as RelatorioAmostra;
    const b = h[h.length - 1] as RelatorioAmostra;
    expect(taxaEventosPorSegundo(a, b)).toEqual({ ok: true, taxa: 20, dtSec: 0.5 });
    expect(h).toHaveLength(5);
  });

  it("silêncio longo vira lacuna", () => {
    let h = anexarAmostra([], am(1_000, 10));
    h = anexarAmostra(h, am(20_000, 400));
    expect(h[1]?.quebra).toBe("lacuna");
  });

  it("limita o histórico ao máximo informado", () => {
    let h: RelatorioAmostra[] = [];
    for (let i = 0; i < 130; i++) h = anexarAmostra(h, am(i * 500, i * 10), 120);
    expect(h).toHaveLength(120);
    expect(h[0]?.rxMs).toBe(10 * 500);
    expect(h[119]?.eventos_total).toBe(129 * 10);
  });
});

describe("serieTaxaJanela", () => {
  it("gera um ponto por par e não plota o passo de reinício", () => {
    let h: RelatorioAmostra[] = [];
    h = anexarAmostra(h, am(0, 0));
    h = anexarAmostra(h, am(500, 10));
    h = anexarAmostra(h, am(1_000, 20));
    h = anexarAmostra(h, am(1_500, 0)); // reinício
    h = anexarAmostra(h, am(2_000, 10));
    const s = serieTaxaJanela(h, 60_000, 2_000);
    expect(s).toEqual([
      { tMs: 500, taxa: 20 },
      { tMs: 1_000, taxa: 20 },
      { tMs: 2_000, taxa: 20 },
    ]);
  });

  it("respeita a janela de tempo", () => {
    let h: RelatorioAmostra[] = [];
    for (let i = 0; i < 10; i++) h = anexarAmostra(h, am(i * 1_000, i * 20));
    const s = serieTaxaJanela(h, 3_000, 9_000);
    expect(s.map((p) => p.tMs)).toEqual([6_000, 7_000, 8_000, 9_000]);
  });
});

describe("amostraDeFiltragem", () => {
  it("converte o estado em amostra", () => {
    const a = amostraDeFiltragem({
      eventos_total: 15,
      eventos_por_mu: [
        { idMU: 1, qtd: 10 },
        { idMU: 2, qtd: 5 },
      ],
      rx_iso: "2026-12-07T18:20:26.998893Z",
    });
    expect(a?.eventos_total).toBe(15);
    expect(a?.porMu).toEqual({ 1: 10, 2: 5 });
    expect(a?.rxMs).toBe(Date.parse("2026-12-07T18:20:26.998893Z"));
  });

  it("rx_iso ausente ou inválido → null", () => {
    expect(amostraDeFiltragem({ eventos_total: 1, eventos_por_mu: [], rx_iso: null })).toBeNull();
    expect(amostraDeFiltragem({ eventos_total: 1, eventos_por_mu: [], rx_iso: "x" })).toBeNull();
  });
});