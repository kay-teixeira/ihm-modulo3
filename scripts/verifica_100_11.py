#!/usr/bin/env python
"""Verifica o 100/11 de ponta a ponta no seu backend (so biblioteca padrao).

Como funciona: este script abre um socket UDP que faz o papel do Modulo 1, chama
POST /api/comandos/medicao e confere o pacote EXATO que o backend enviou.

Pre-requisito: backend no ar com o envio apontado para este script:
  $env:UDP_BROADCAST_IP="127.0.0.1"; $env:UDP_TX_PORT="3334"
Uso:
  python scripts\\verifica_100_11.py --api http://127.0.0.1:8000 --capture-port 3334
"""
import argparse, json, socket, sys, urllib.request, urllib.error

ap = argparse.ArgumentParser()
ap.add_argument("--api", default="http://127.0.0.1:8000")
ap.add_argument("--capture-port", type=int, default=3334)
a = ap.parse_args()

cap = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    cap.bind(("127.0.0.1", a.capture_port))
except OSError as e:
    print(f"ERRO: nao consegui abrir a porta {a.capture_port}: {e}\n"
          "Feche o sniffer (scripts\\sniff_tx.py) ou use outra porta.")
    sys.exit(2)
cap.settimeout(2.0)

res = []
def check(nome, ok, detalhe=""):
    res.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {nome}" + (f"  -> {detalhe}" if detalhe and not ok else ""))

def post(body):
    req = urllib.request.Request(a.api + "/api/comandos/medicao", data=body.encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"

def esvazia():
    cap.settimeout(0.2)
    try:
        while True:
            cap.recvfrom(65535)
    except socket.timeout:
        pass
    cap.settimeout(2.0)

def recebe():
    try:
        return cap.recvfrom(65535)[0]
    except socket.timeout:
        return None

def exige_pacote(nome, body, esperado):
    esvazia()
    st, txt = post(body)
    if st != 200:
        check(nome, False, f"API respondeu HTTP {st}: {txt[:200]}")
        return
    raw = recebe()
    if raw is None:
        check(nome, False, "a API respondeu 200 mas NADA chegou na porta de captura "
                           "(confira UDP_BROADCAST_IP=127.0.0.1 e UDP_TX_PORT)")
        return
    try:
        pkt = json.loads(raw.decode("utf-8"))
    except Exception as e:
        check(nome, False, f"pacote nao e JSON: {raw[:120]!r}")
        return
    campos_ok = list(pkt.keys()) == ["URI", "idMU", "parametro", "valor", "reconhecimento"]
    igual = pkt == esperado and type(pkt.get("valor")) is type(esperado["valor"]) \
        and pkt.get("reconhecimento") is False
    check(nome, igual and campos_ok,
          f"recebido={raw.decode('utf-8','replace')} esperado={json.dumps(esperado)} "
          f"(ordem dos campos ok={campos_ok})")

print("== O que SAI para o Modulo 1 ==")
exige_pacote("A. idMU 1, taxa, valor 100 (inteiro)",
             '{"idMU":1,"parametro":"taxa","valor":100}',
             {"URI": "100/11", "idMU": 1, "parametro": "taxa", "valor": 100, "reconhecimento": False})
exige_pacote("B. valor decimal 0.5 e idMU 2",
             '{"idMU":2,"parametro":"taxa","valor":0.5}',
             {"URI": "100/11", "idMU": 2, "parametro": "taxa", "valor": 0.5, "reconhecimento": False})
exige_pacote("C. 'reconhecimento: true' no corpo e IGNORADO (sai false)",
             '{"idMU":1,"parametro":"taxa","valor":100,"reconhecimento":true}',
             {"URI": "100/11", "idMU": 1, "parametro": "taxa", "valor": 100, "reconhecimento": False})

print("\n== O que a API RECUSA (nada pode sair) ==")
invalidos = {
    "D. sem valor": '{"idMU":1,"parametro":"taxa"}',
    "E. valor texto": '{"idMU":1,"parametro":"taxa","valor":"abc"}',
    "F. idMU 0": '{"idMU":0,"parametro":"taxa","valor":10}',
    "G. parametro vazio": '{"idMU":1,"parametro":"","valor":10}',
    "H. valor booleano": '{"idMU":1,"parametro":"taxa","valor":true}',
}
for nome, body in invalidos.items():
    esvazia()
    st, txt = post(body)
    saiu = recebe() is not None
    ok = st == 422 and not saiu and "reconhecimento" not in txt.lower()
    det = f"HTTP {st}, saiu pacote={saiu}, menciona reconhecimento={'reconhecimento' in txt.lower()}"
    check(nome, ok, det)

print()
if all(res):
    print(f"RESULTADO: tudo certo ({len(res)} verificacoes). O 100/11 desta versao esta correto.")
    sys.exit(0)
print(f"RESULTADO: {res.count(False)} de {len(res)} verificacoes FALHARAM. Esta versao NAO esta pronta.")
sys.exit(1)
