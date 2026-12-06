#!/usr/bin/env python3
"""Simulador UDP do Módulo 5 — apenas biblioteca padrão (seção 10)."""

from __future__ import annotations

import argparse
import json
import random
import socket
import sys
import time
import urllib.error
import urllib.request
from copy import deepcopy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "contracts" / "examples"
STATE_PATH = Path(__file__).resolve().parent / ".sim_state.json"

POLIGONO_MAIOR = [
    [-18.9100, -48.2550],
    [-18.9000, -48.2550],
    [-18.9000, -48.2450],
    [-18.9100, -48.2450],
]


def load_example(name: str) -> dict[str, Any]:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def http_json(
    url: str,
    method: str = "GET",
    timeout: float = 5.0,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = None
    headers: dict[str, str] = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class IdStore:
    def __init__(self, path: Path = STATE_PATH) -> None:
        self.path = path
        self.next_id = 1
        self.last_poligono: list[list[float]] | None = None
        self.last_area = "ZONA_LESTE"
        self._load()

    def _load(self) -> None:
        if not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.next_id = int(data.get("next_id", 1))
            self.last_poligono = data.get("last_poligono")
            self.last_area = data.get("last_area", "ZONA_LESTE")
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass

    def save(self) -> None:
        payload = {
            "next_id": self.next_id,
            "last_poligono": self.last_poligono,
            "last_area": self.last_area,
        }
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def alloc(self) -> int:
        value = self.next_id
        self.next_id += 1
        self.save()
        return value

    def reset(self, start: int = 1) -> None:
        self.next_id = start
        self.last_poligono = None
        self.save()


class UdpSender:
    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send_raw(self, data: bytes) -> None:
        self.sock.sendto(data, (self.host, self.port))

    def send_json(self, obj: dict[str, Any], copies: int = 3, gap_ms: float = 2.0) -> None:
        payload = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        for i in range(copies):
            self.send_raw(payload)
            if i + 1 < copies and gap_ms > 0:
                time.sleep(gap_ms / 1000.0)

    def close(self) -> None:
        self.sock.close()


def stamp(obj: dict[str, Any], fixed: str | None) -> dict[str, Any]:
    out = deepcopy(obj)
    if fixed:
        out["timestamp"] = fixed
    return out


def build_abertura(
    ids: IdStore,
    area: str,
    poligono: list[list[float]] | None = None,
    qtd: int = 612,
    fixed_ts: str | None = None,
    id_alarme: int | None = None,
) -> dict[str, Any]:
    base = load_example("105_1_abertura.json")
    base = stamp(base, fixed_ts)
    base["id_alarme"] = id_alarme if id_alarme is not None else ids.alloc()
    base["area_afetada"] = area
    base["qtd_pacotes_associados"] = qtd
    if poligono is not None:
        base["poligono"] = poligono
    ids.last_poligono = deepcopy(base["poligono"])
    ids.last_area = area
    ids.save()
    return base


def build_restab(
    ids: IdStore,
    area: str | None = None,
    fixed_ts: str | None = None,
    id_alarme: int | None = None,
) -> dict[str, Any]:
    base = load_example("105_1_restabelecimento.json")
    base = stamp(base, fixed_ts)
    base["id_alarme"] = id_alarme if id_alarme is not None else ids.alloc()
    base["area_afetada"] = area or ids.last_area
    if ids.last_poligono:
        base["poligono"] = deepcopy(ids.last_poligono)
    return base


def build_osc(
    ids: IdStore,
    id_consumidor: int,
    fixed_ts: str | None = None,
    id_alarme: int | None = None,
) -> dict[str, Any]:
    base = load_example("105_2_oscilacao.json")
    base = stamp(base, fixed_ts)
    base["id_alarme"] = id_alarme if id_alarme is not None else ids.alloc()
    base["id_consumidor"] = id_consumidor
    return base


def snapshot(api: str) -> tuple[dict[str, Any], dict[str, Any]]:
    return http_json(f"{api.rstrip('/')}/api/state"), http_json(
        f"{api.rstrip('/')}/api/metrics"
    )


def count_regional_ativo(state: dict[str, Any], area: str | None = None) -> int:
    n = 0
    for a in state.get("alertas", []):
        if a.get("tipo") != "REGIONAL" or a.get("estado") != "ATIVO":
            continue
        if area and a.get("area_afetada") != area:
            continue
        if a.get("poligono"):
            n += 1
    return n


def find_alerta(state: dict[str, Any], alerta_id: str) -> dict[str, Any] | None:
    for a in state.get("alertas", []):
        if a.get("alerta_id") == alerta_id:
            return a
    return None


def assert_row(name: str, ok: bool, detail: str, rows: list[tuple[str, str, str]]) -> None:
    rows.append((name, "PASS" if ok else "FAIL", detail))


def run_assert(scenario: str, before: tuple[dict, dict], after: tuple[dict, dict], args: argparse.Namespace) -> int:
    b_state, b_met = before
    a_state, a_met = after
    rows: list[tuple[str, str, str]] = []

    d_dup = int(a_met.get("duplicados_descartados", 0)) - int(b_met.get("duplicados_descartados", 0))
    d_proc = int(a_met.get("processados", 0)) - int(b_met.get("processados", 0))
    d_inv = int(a_met.get("invalidos", 0)) - int(b_met.get("invalidos", 0))

    if scenario == "abertura":
        ativos = count_regional_ativo(a_state, args.area)
        assert_row("REGIONAL ATIVO c/ polígono", ativos >= 1, f"ativos={ativos}", rows)
        assert_row("+2 duplicados", d_dup >= 2, f"delta_dup={d_dup}", rows)
        assert_row("+1 processado", d_proc >= 1, f"delta_proc={d_proc}", rows)
    elif scenario == "oscilacao":
        oid = f"OSC-{args.id_consumidor}"
        alerta = find_alerta(a_state, oid)
        assert_row("alerta OSCILACAO existe", alerta is not None, oid, rows)
        if alerta:
            assert_row("sem marcador", "marcador" not in alerta, str(alerta.keys()), rows)
            assert_row("sem poligono", "poligono" not in alerta, str(alerta.keys()), rows)
            assert_row("sem visivel_no_mapa", "visivel_no_mapa" not in alerta, str(alerta.keys()), rows)
        soe_n = sum(1 for s in a_state.get("soe", []) if s.get("uri") == "105/2" and s.get("id_alarme") is not None)
        soe_b = sum(1 for s in b_state.get("soe", []) if s.get("uri") == "105/2" and s.get("id_alarme") is not None)
        assert_row("+1 SOE 105/2", soe_n >= soe_b + 1 or (alerta is not None and alerta.get("ocorrencias", 0) >= 1), f"{soe_b}->{soe_n}", rows)
        if alerta and alerta.get("ocorrencias", 0) >= 2:
            assert_row("ocorrencias>=2 (reexecução)", True, str(alerta.get("ocorrencias")), rows)
    elif scenario == "restabelecimento":
        regs = [a for a in a_state.get("alertas", []) if a.get("tipo") == "REGIONAL"]
        norm = [a for a in regs if a.get("estado") == "NORMALIZADO" and a.get("poligono") is None]
        assert_row("há NORMALIZADO sem polígono", len(norm) >= 1, str(len(norm)), rows)
        ativos = count_regional_ativo(a_state, args.area)
        assert_row("0 polígonos ativos na área", ativos == 0, str(ativos), rows)
    elif scenario == "reabertura":
        regs = [
            a
            for a in a_state.get("alertas", [])
            if a.get("tipo") == "REGIONAL" and a.get("area_afetada") == args.area
        ]
        # Após abertura→reabertura→restab: exatamente um NORMALIZADO (histórico) e 0 ATIVO.
        norm = [a for a in regs if a.get("estado") == "NORMALIZADO"]
        ativos = [a for a in regs if a.get("estado") == "ATIVO"]
        assert_row("0 ATIVO na área", len(ativos) == 0, str(len(ativos)), rows)
        assert_row("≥1 NORMALIZADO", len(norm) >= 1, str(len(norm)), rows)
        if norm:
            assert_row("atualizacoes>=1", norm[-1].get("atualizacoes", 0) >= 1, str(norm[-1].get("atualizacoes")), rows)
            assert_row("poligono null", norm[-1].get("poligono") is None, str(norm[-1].get("poligono")), rows)
    elif scenario == "outra_zona":
        sul = [a for a in a_state.get("alertas", []) if a.get("area_afetada") == "ZONA_SUL" and a.get("tipo") == "REGIONAL"]
        assert_row("alerta ZONA_SUL rastreado", len(sul) >= 1, str(len(sul)), rows)
        if sul:
            assert_row("visivel_no_mapa=false (log_only)", sul[0].get("visivel_no_mapa") is False, str(sul[0].get("visivel_no_mapa")), rows)
        osc = find_alerta(a_state, "OSC-54502")
        assert_row("OSC-54502 fora_de_foco", osc is not None and osc.get("fora_de_foco") is True, str(osc), rows)
    elif scenario == "restab_orfao":
        soe = [s for s in a_state.get("soe", []) if s.get("motivo") == "RESTABELECIMENTO_SEM_ABERTURA"]
        assert_row("SOE RESTABELECIMENTO_SEM_ABERTURA", len(soe) >= 1, str(len(soe)), rows)
        assert_row("0 ativos", count_regional_ativo(a_state) == count_regional_ativo(b_state), "ok", rows)
    elif scenario == "fora_de_ordem":
        soe = [s for s in a_state.get("soe", []) if s.get("motivo") == "OBSOLETO_FORA_DE_ORDEM"]
        diag = []
        try:
            diag = http_json(f"{args.api.rstrip('/')}/api/diagnostico").get("items", [])
        except Exception:
            pass
        obso = soe or [d for d in diag if d.get("motivo") == "OBSOLETO_FORA_DE_ORDEM"]
        assert_row("OBSOLETO_FORA_DE_ORDEM", len(obso) >= 1, str(len(obso)), rows)
        assert_row("0 polígonos ativos", count_regional_ativo(a_state) == 0, str(count_regional_ativo(a_state)), rows)
    elif scenario == "perda_copias":
        assert_row("ambos processados (+2)", d_proc >= 2, f"delta_proc={d_proc}", rows)
        copias = a_met.get("eventos_com_1_2_3_copias", {})
        assert_row("estatística de cópias presente", isinstance(copias, dict), str(copias), rows)
    elif scenario == "malformados":
        assert_row("+14 inválidos", d_inv >= 14, f"delta_inv={d_inv}", rows)
        health = http_json(f"{args.api.rstrip('/')}/api/health")
        assert_row("health ok/degraded", health.get("status") in {"ok", "degraded"}, str(health.get("status")), rows)
    elif scenario == "uris_tr03":
        med = a_state.get("medicao_por_mu") or {}
        assert_row("medicao_por_mu tem MU", len(med) >= 1, str(list(med.keys())), rows)
        prot = [a for a in a_state.get("alertas", []) if a.get("tipo") == "PROTECAO"]
        assert_row("alerta PROTECAO", len(prot) >= 1, str(len(prot)), rows)
        f4 = a_state.get("filtragem_mod4")
        assert_row("filtragem_mod4 presente", f4 is not None, str(f4), rows)
        atu = a_state.get("atuadores") or {}
        assert_row("atuadores tem rele", len(atu) >= 1, str(list(atu.keys())), rows)
        falha = [a for a in a_state.get("alertas", []) if a.get("tipo") == "ATUACAO"]
        assert_row("alerta ATUACAO", len(falha) >= 1, str(len(falha)), rows)
    elif scenario == "medicao":
        med = a_state.get("medicao_por_mu") or {}
        assert_row("3 MUs em medicao_por_mu", len(med) >= 3, str(list(med.keys())), rows)
        soe_99 = [s for s in a_state.get("soe", []) if str(s.get("uri", "")).startswith("99/")]
        # No máximo 1 SOE por MU (99/2); sem flood por pacote 99/1.
        assert_row("SOE 99/x limitado", len(soe_99) <= 3, str(len(soe_99)), rows)
    elif scenario == "protecao":
        prot1 = find_alerta(a_state, "PROT-1")
        assert_row("PROT-1 NORMALIZADO", prot1 is not None and prot1.get("estado") == "NORMALIZADO", str(prot1), rows)
        prot2 = find_alerta(a_state, "PROT-2")
        assert_row("PROT-2 sem fantasma", prot2 is None, str(prot2), rows)
        soe_orfao = [
            s for s in a_state.get("soe", [])
            if s.get("motivo") == "PROTECAO_FIM_SEM_INICIO"
        ]
        assert_row("SOE FIM órfão", len(soe_orfao) >= 1, str(len(soe_orfao)), rows)
    elif scenario == "filtragem_mod4":
        f4 = a_state.get("filtragem_mod4") or {}
        assert_row("filtragem_mod4 presente", bool(f4), str(f4), rows)
        assert_row("sem_comunicacao apos silencio", f4.get("sem_comunicacao") is True, str(f4.get("sem_comunicacao")), rows)
        soe_104 = [s for s in a_state.get("soe", []) if s.get("uri") == "104/1"]
        assert_row("104/1 fora do SOE", len(soe_104) == 0, str(len(soe_104)), rows)
    elif scenario == "atuador_estado":
        at = (a_state.get("atuadores") or {}).get("1")
        assert_row("rele 1 FECHADO", at is not None and at.get("estado_atual") == "FECHADO", str(at), rows)
        soe_est = [s for s in a_state.get("soe", []) if s.get("motivo") == "ATUADOR_ESTADO"]
        assert_row("SOE so em mudanca", len(soe_est) >= 1, str(len(soe_est)), rows)
    elif scenario == "atuador_falha":
        at = (a_state.get("atuadores") or {}).get("1")
        assert_row("falha_atuacao", at is not None and at.get("falha_atuacao") is True, str(at), rows)
        alerta = find_alerta(a_state, "ATU-1")
        assert_row("alerta ATU-1", alerta is not None, str(alerta), rows)
        soe_f = [s for s in a_state.get("soe", []) if s.get("motivo") == "ATUADOR_FALHA"]
        assert_row("SOE ATUADOR_FALHA", len(soe_f) >= 1, str(len(soe_f)), rows)
    elif scenario == "comando_atuador":
        at = (a_state.get("atuadores") or {}).get("1")
        ultimo = (at or {}).get("ultimo_comando") or {}
        assert_row(
            "comando CONFIRMADO",
            ultimo.get("estado") == "CONFIRMADO",
            str(ultimo),
            rows,
        )
        soe_e = [s for s in a_state.get("soe", []) if s.get("status") == "ENVIADO"]
        assert_row("SOE ENVIADO", len(soe_e) >= 1, str(len(soe_e)), rows)
        d_conf = int(a_met.get("comandos_confirmados", 0)) - int(b_met.get("comandos_confirmados", 0))
        assert_row("metricas confirmados", d_conf >= 1, str(d_conf), rows)
    elif scenario == "comando_medicao":
        soe_p = [s for s in a_state.get("soe", []) if s.get("motivo") == "PARAMETRO_100_11"]
        assert_row("SOE PARAMETRO_100_11", len(soe_p) >= 1, str(len(soe_p)), rows)
        d_cmd = int(a_met.get("comandos_enviados", 0)) - int(b_met.get("comandos_enviados", 0))
        assert_row("comandos_enviados", d_cmd >= 1, str(d_cmd), rows)
    elif scenario == "stress":
        health = http_json(f"{args.api.rstrip('/')}/api/health")
        lag = a_met.get("loop_lag_ms", {})
        lat = a_met.get("lat_proc_ms", {})
        req = float(getattr(args, "stress_requested_pps", args.rate_pps or 5000))
        eff = float(getattr(args, "stress_effective_pps", 0.0))
        assert_row("health responde", health.get("status") in {"ok", "degraded"}, str(health.get("status")), rows)
        assert_row(
            "taxa efetiva >= 90% da pedida",
            eff >= 0.9 * req,
            f"{eff:.1f}/{req:.0f} pps",
            rows,
        )
        assert_row("loop_lag_ms.p99 < 50", float(lag.get("p99", 0)) < 50.0, str(lag), rows)
        assert_row("lat_proc_ms.p95 < 100", float(lat.get("p95", 0)) < 100.0, str(lat), rows)
    elif scenario == "completo":
        assert_row("servidor vivo", True, "ok", rows)
        health = http_json(f"{args.api.rstrip('/')}/api/health")
        assert_row("health", health.get("udp_bound") is True, str(health.get("udp_bound")), rows)

    print(f"\n--assert {scenario}")
    print(f"{'check':<40} {'result':<6} detail")
    print("-" * 80)
    failed = 0
    for name, result, detail in rows:
        print(f"{name:<40} {result:<6} {detail}")
        if result == "FAIL":
            failed += 1
    print("-" * 80)
    print("PASS" if failed == 0 else "FAIL")
    return 0 if failed == 0 else 1


def scenario_malformados(sender: UdpSender) -> None:
    payloads: list[bytes] = [
        b"",
        b'{"URI":"105/1"',
        b"\xff\xfe",
        b"[1,2,3]",
        b"NaN",
        b'{"id_alarme":1}',
        b'{"URI":"999/9"}',
        json.dumps({**load_example("105_1_abertura.json"), "id_alarme": "1"}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "id_alarme": True}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "id_alarme": 1.5}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "id_alarme": 0}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "codigo_evento": 7}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "timestamp": "x"}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "poligono": [[1, 2], [3, 4]]}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "poligono": [[200, -48], [-18, -48], [-18, -47]]}).encode(),
        json.dumps({**load_example("105_1_abertura.json"), "causa_raiz": "x" * 5000}).encode(),
    ]
    for p in payloads:
        sender.send_raw(p)
        time.sleep(0.002)


def build_99_1(id_mu: int, *, corrente: float = 18.2) -> dict[str, Any]:
    payload = load_example("99_1_medicao.json")
    payload["idMU"] = id_mu
    payload["idAtivo"] = f"TR{id_mu}"
    if payload.get("medidas"):
        payload["medidas"][0]["corrente"] = corrente
    return payload


def build_99_2(id_mu: int, *, variavel: str = "corrente", fase: str = "B") -> dict[str, Any]:
    payload = load_example("99_2_descrepante.json")
    payload["idMU"] = id_mu
    payload["idAtivo"] = f"TR{id_mu}"
    payload["variavelDescrepante"] = variavel
    payload["faseDescrepante"] = fase
    return payload


def build_102_1(
    id_mu: int,
    *,
    status: str = "INICIO",
    tipo: str = "ANSI_50",
) -> dict[str, Any]:
    payload = load_example("102_1_protecao.json")
    payload["idMU"] = id_mu
    payload["status_evento"] = status
    payload["tipo_falha"] = tipo
    return payload


def build_104_1(
    *,
    total: int = 15,
    por_mu: list[dict[str, int]] | None = None,
) -> dict[str, Any]:
    payload = load_example("104_1_filtragem.json")
    payload["eventos_total"] = total
    payload["eventos_por_mu"] = por_mu if por_mu is not None else payload["eventos_por_mu"]
    return payload


def build_106_2(id_rele: int, estado: str = "ABERTO") -> dict[str, Any]:
    payload = load_example("106_2_estado.json")
    payload["id_rele"] = id_rele
    payload["estado_atual"] = estado
    return payload


def build_106_3(
    id_rele: int,
    *,
    comandado: str = "ABERTO",
    atual: str = "FECHADO",
) -> dict[str, Any]:
    payload = load_example("106_3_falha.json")
    payload["id_rele"] = id_rele
    payload["estado_comandado"] = comandado
    payload["estado_atual"] = atual
    return payload


def scenario_medicao(sender: UdpSender) -> None:
    for mu in (1, 2, 3):
        sender.send_json(build_99_1(mu), copies=1, gap_ms=0)
        time.sleep(0.02)
        sender.send_json(build_99_2(mu), copies=1, gap_ms=0)
        time.sleep(0.02)


def scenario_protecao(sender: UdpSender) -> None:
    sender.send_json(build_102_1(1, status="INICIO"), copies=1, gap_ms=0)
    time.sleep(0.05)
    sender.send_json(build_102_1(1, status="FIM"), copies=1, gap_ms=0)
    time.sleep(0.05)
    sender.send_json(build_102_1(2, status="FIM"), copies=1, gap_ms=0)


def scenario_filtragem_mod4(sender: UdpSender) -> None:
    for _ in range(3):
        sender.send_json(build_104_1(), copies=1, gap_ms=0)
        time.sleep(0.5)
    sender.send_json(build_104_1(total=0, por_mu=[]), copies=1, gap_ms=0)
    # Silêncio > MOD4_SILENCIO_S (padrão 2s); e2e espera assert após sleep no run_assert.
    time.sleep(2.5)


def scenario_atuador_estado(sender: UdpSender) -> None:
    sender.send_json(build_106_2(1, "ABERTO"), copies=1, gap_ms=0)
    time.sleep(0.05)
    sender.send_json(build_106_2(1, "FECHADO"), copies=1, gap_ms=0)


def scenario_atuador_falha(sender: UdpSender) -> None:
    sender.send_json(build_106_3(1), copies=1, gap_ms=0)


def scenario_comando_atuador(sender: UdpSender, args: argparse.Namespace) -> None:
    api = args.api.rstrip("/")
    http_json(
        f"{api}/api/comandos/atuador",
        method="POST",
        body={"id_rele": 1, "comando": "ABRIR"},
    )
    time.sleep(0.1)
    # Confirma o comando com 106/2 no estado alvo.
    sender.send_json(build_106_2(1, "ABERTO"), copies=1, gap_ms=0)
    time.sleep(0.15)


def scenario_comando_medicao(args: argparse.Namespace) -> None:
    api = args.api.rstrip("/")
    http_json(
        f"{api}/api/comandos/medicao",
        method="POST",
        body={"idMU": 1, "parametro": "freqEnvioMS", "valor": 100.0},
    )


def scenario_stress(sender: UdpSender, ids: IdStore, args: argparse.Namespace) -> None:
    """Envia 99/1 reais em lotes por tick (perf_counter); sem sleep por pacote."""
    rate = int(args.rate_pps or 5000)
    dur = float(args.duracao_s or 10.0)
    tick_s = 0.01
    per_tick = max(1, int(round(rate * tick_s)))
    mus = list(range(1, 11))
    payloads = [
        json.dumps(build_99_1(mu), ensure_ascii=False).encode("utf-8")
        for mu in mus
    ]

    t_start = time.perf_counter()
    end = t_start + dur
    n = 0
    next_105 = t_start + 1.0
    next_health = t_start
    tick_idx = 0

    while True:
        now = time.perf_counter()
        if now >= end:
            break
        # Lote deste tick (sem sleep entre datagramas).
        for _ in range(per_tick):
            sender.send_raw(payloads[n % len(payloads)])
            n += 1
        now = time.perf_counter()
        if now >= next_105:
            sender.send_json(
                build_abertura(ids, args.area, fixed_ts=args.timestamp_fixo),
                copies=1,
                gap_ms=0,
            )
            next_105 = now + 1.0
        if now >= next_health:
            try:
                http_json(f"{args.api.rstrip('/')}/api/health", timeout=1.0)
            except Exception:
                pass
            next_health = now + 0.05
        tick_idx += 1
        # Ritmo pelo relógio monotônico: dorme só o resto do tick.
        next_tick_at = t_start + tick_idx * tick_s
        sleep_for = next_tick_at - time.perf_counter()
        if sleep_for > 0:
            time.sleep(sleep_for)

    elapsed = max(time.perf_counter() - t_start, 1e-9)
    effective = n / elapsed
    args.stress_requested_pps = float(rate)
    args.stress_effective_pps = float(effective)
    print(
        f"stress taxa efetiva: {effective:.1f} pps "
        f"(pedida {rate}, enviados={n}, dur={elapsed:.2f}s, lote={per_tick}/tick)"
    )


def run_scenario(args: argparse.Namespace) -> int:
    ids = IdStore()
    if args.reset_ids:
        ids.reset(args.id_inicial or 1)
    elif args.id_inicial is not None:
        ids.next_id = args.id_inicial
        ids.save()

    sender = UdpSender(args.host, args.port)
    before = None
    if args.assert_mode:
        before = snapshot(args.api)

    random.seed(args.seed)
    try:
        sc = args.scenario
        if sc == "abertura":
            sender.send_json(build_abertura(ids, args.area, fixed_ts=args.timestamp_fixo), args.copias, args.gap_ms)
        elif sc == "oscilacao":
            sender.send_json(build_osc(ids, args.id_consumidor, args.timestamp_fixo), args.copias, args.gap_ms)
        elif sc == "restabelecimento":
            sender.send_json(build_restab(ids, args.area, args.timestamp_fixo), args.copias, args.gap_ms)
        elif sc == "completo":
            sender.send_json(build_abertura(ids, args.area, fixed_ts=args.timestamp_fixo), args.copias, args.gap_ms)
            time.sleep(args.intervalo_s)
            sender.send_json(build_osc(ids, args.id_consumidor, args.timestamp_fixo), args.copias, args.gap_ms)
            time.sleep(args.intervalo_s)
            sender.send_json(build_restab(ids, args.area, args.timestamp_fixo), args.copias, args.gap_ms)
            time.sleep(args.intervalo_s)
            scenario_malformados(sender)
        elif sc == "reabertura":
            sender.send_json(build_abertura(ids, args.area, qtd=100, fixed_ts=args.timestamp_fixo), args.copias, args.gap_ms)
            time.sleep(args.intervalo_s)
            sender.send_json(
                build_abertura(ids, args.area, poligono=POLIGONO_MAIOR, qtd=900, fixed_ts=args.timestamp_fixo),
                args.copias,
                args.gap_ms,
            )
            time.sleep(args.intervalo_s)
            sender.send_json(build_restab(ids, args.area, args.timestamp_fixo), args.copias, args.gap_ms)
        elif sc == "outra_zona":
            sender.send_json(build_abertura(ids, "ZONA_SUL", fixed_ts=args.timestamp_fixo), args.copias, args.gap_ms)
            time.sleep(args.intervalo_s)
            sender.send_json(build_restab(ids, "ZONA_SUL", args.timestamp_fixo), args.copias, args.gap_ms)
            time.sleep(args.intervalo_s)
            sender.send_json(build_osc(ids, 54502, args.timestamp_fixo), args.copias, args.gap_ms)
        elif sc == "restab_orfao":
            sender.send_json(build_restab(ids, args.area, args.timestamp_fixo), args.copias, args.gap_ms)
        elif sc == "fora_de_ordem":
            # Reserva dois ids: abertura=N, restab=N+1; envia restab antes.
            id_ab = ids.alloc()
            id_re = ids.alloc()
            rest = build_restab(ids, args.area, args.timestamp_fixo, id_alarme=id_re)
            ab = build_abertura(ids, args.area, fixed_ts=args.timestamp_fixo, id_alarme=id_ab)
            # Cópias intercaladas
            for i in range(args.copias):
                sender.send_json(rest, copies=1, gap_ms=0)
                sender.send_json(ab, copies=1, gap_ms=0)
                time.sleep(args.gap_ms / 1000.0)
        elif sc == "perda_copias":
            a = build_abertura(ids, args.area, fixed_ts=args.timestamp_fixo)
            b = build_abertura(ids, args.area, fixed_ts=args.timestamp_fixo, qtd=50)
            sender.send_json(a, copies=1, gap_ms=0)
            time.sleep(0.05)
            sender.send_json(b, copies=2, gap_ms=args.gap_ms)
        elif sc == "malformados":
            scenario_malformados(sender)
        elif sc == "uris_tr03":
            sender.send_json(build_99_1(1), copies=1, gap_ms=0)
            time.sleep(0.01)
            sender.send_json(build_99_2(1), copies=1, gap_ms=0)
            time.sleep(0.01)
            sender.send_json(build_102_1(1, status="INICIO"), copies=1, gap_ms=0)
            time.sleep(0.01)
            sender.send_json(build_104_1(), copies=1, gap_ms=0)
            time.sleep(0.01)
            sender.send_json(build_106_2(1, "ABERTO"), copies=1, gap_ms=0)
            time.sleep(0.01)
            sender.send_json(build_106_3(1), copies=1, gap_ms=0)
        elif sc == "medicao":
            scenario_medicao(sender)
        elif sc == "protecao":
            scenario_protecao(sender)
        elif sc == "filtragem_mod4":
            scenario_filtragem_mod4(sender)
        elif sc == "atuador_estado":
            scenario_atuador_estado(sender)
        elif sc == "atuador_falha":
            scenario_atuador_falha(sender)
        elif sc == "comando_atuador":
            scenario_comando_atuador(sender, args)
        elif sc == "comando_medicao":
            scenario_comando_medicao(args)
        elif sc == "stress":
            scenario_stress(sender, ids, args)
        else:
            print(f"Cenário desconhecido: {sc}", file=sys.stderr)
            return 2
    finally:
        sender.close()

    if args.assert_mode:
        time.sleep(0.5)
        assert before is not None
        after = snapshot(args.api)
        return run_assert(args.scenario, before, after, args)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Simulador UDP Módulo 5 → Módulo 3")
    p.add_argument("--scenario", required=True, choices=[
        "abertura", "oscilacao", "restabelecimento", "completo", "reabertura",
        "outra_zona", "restab_orfao", "fora_de_ordem", "perda_copias",
        "malformados", "uris_tr03", "medicao", "protecao", "filtragem_mod4",
        "atuador_estado", "atuador_falha", "comando_atuador", "comando_medicao",
        "stress",
    ])
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=333)
    p.add_argument("--area", default="ZONA_LESTE")
    p.add_argument("--id-consumidor", type=int, default=123456)
    p.add_argument("--intervalo-s", type=float, default=2.0)
    p.add_argument("--copias", type=int, default=3)
    p.add_argument("--gap-ms", type=float, default=2.0)
    p.add_argument("--api", default="http://127.0.0.1:8000")
    p.add_argument("--assert", dest="assert_mode", action="store_true")
    p.add_argument("--rate-pps", type=int, default=None)
    p.add_argument("--duracao-s", type=float, default=None)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--timestamp-fixo", default=None)
    p.add_argument("--id-inicial", type=int, default=None)
    p.add_argument("--reset-ids", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run_scenario(args)
    except urllib.error.URLError as exc:
        print(f"Falha ao consultar API {args.api}: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Erro de rede/UDP: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
