#!/usr/bin/env python3
"""Executa todos os cenários do simulador com --assert (seção 10.3)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "scripts" / "simulador_mod5.py"
PY = sys.executable

SCENARIOS = [
    "abertura",
    "oscilacao",
    "restabelecimento",
    "reabertura",
    "outra_zona",
    "restab_orfao",
    "fora_de_ordem",
    "perda_copias",
    "malformados",
    "uris_tr03",
    "medicao",
    "protecao",
    "filtragem_mod4",
    "atuador_estado",
    "atuador_falha",
    "comando_atuador",
    "comando_medicao",
    "completo",
    # stress por último (mais pesado); duração curta no e2e
    "stress",
]


def reset_backend(api: str, *, required: bool = True) -> None:
    url = f"{api.rstrip('/')}/api/reset"
    req = urllib.request.Request(url, method="POST", data=b"")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 403:
            msg = (
                "ERRO: ENABLE_RESET=false. Reinicie o backend com "
                "$env:ENABLE_RESET='true' para isolar o e2e."
            )
            if required:
                print(msg, file=sys.stderr)
                raise SystemExit(2) from exc
            print(msg.replace("ERRO:", "AVISO:"), file=sys.stderr)
        else:
            raise


def check_backend(api: str, udp_port: int) -> None:
    url = f"{api.rstrip('/')}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            health = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(
            f"ERRO: backend não está no ar em {api} (esperado UDP {udp_port}).\n"
            f"Detalhe: {exc}\n"
            f"Suba com: $env:UDP_PORT={udp_port}; backend\\.venv\\Scripts\\python -m app",
            file=sys.stderr,
        )
        raise SystemExit(2) from exc

    if not health.get("udp_bound"):
        print(
            f"ERRO: backend respondeu mas UDP não está bound "
            f"(udp_bound=false, erro={health.get('udp_bind_error')}). "
            f"Esperado porta {udp_port}.",
            file=sys.stderr,
        )
        raise SystemExit(2)

    bound = int(health.get("udp_port") or -1)
    if bound != udp_port:
        print(
            f"ERRO: backend UDP na porta {bound}, esperado {udp_port}. "
            f"Reinicie com UDP_PORT={udp_port}.",
            file=sys.stderr,
        )
        raise SystemExit(2)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3333)
    # Payloads 99/1 reais são maiores que o sintético antigo; 1000 pps cobre T30.
    parser.add_argument("--stress-pps", type=int, default=1000)
    parser.add_argument("--stress-duracao", type=float, default=3.0)
    args = parser.parse_args()

    check_backend(args.api, args.port)
    reset_backend(args.api)

    # IDs limpos no início (só reseta o arquivo; não envia pacote).
    state_path = ROOT / "scripts" / ".sim_state.json"
    state_path.write_text(
        json.dumps({"next_id": 1, "last_poligono": None, "last_area": "ZONA_LESTE"}, indent=2),
        encoding="utf-8",
    )

    failed = []
    for sc in SCENARIOS:
        # Isola só cenários que exigem estado limpo; mantém abertura→…→restabelecimento.
        if sc in {
            "restab_orfao",
            "fora_de_ordem",
            "perda_copias",
            "reabertura",
            "medicao",
            "protecao",
            "filtragem_mod4",
            "atuador_estado",
            "atuador_falha",
            "comando_atuador",
            "comando_medicao",
            "uris_tr03",
            "stress",
        }:
            reset_backend(args.api)
            time.sleep(0.15)
        cmd = [
            PY,
            str(SIM),
            "--scenario",
            sc,
            "--host",
            args.host,
            "--port",
            str(args.port),
            "--api",
            args.api,
            "--assert",
        ]
        if sc == "stress":
            cmd.extend(["--rate-pps", str(args.stress_pps), "--duracao-s", str(args.stress_duracao)])
        if sc == "oscilacao":
            # duas execuções para ocorrencias=2
            subprocess.run(cmd, cwd=str(ROOT), check=False)
        if sc == "restabelecimento":
            # Garante ATIVO + last_poligono antes do restab (cenário isolável).
            subprocess.run(
                [
                    PY, str(SIM), "--scenario", "abertura",
                    "--host", args.host, "--port", str(args.port), "--api", args.api,
                ],
                cwd=str(ROOT),
                check=False,
            )
            time.sleep(0.3)
        print(f"\n===== e2e: {sc} =====")
        proc = subprocess.run(cmd, cwd=str(ROOT))
        if proc.returncode != 0:
            failed.append(sc)

    print("\n===== resumo e2e =====")
    if failed:
        print("FAIL:", ", ".join(failed))
        return 1
    print("PASS: todos os cenários")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
