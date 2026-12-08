#!/usr/bin/env python
"""Modulo 1 de mentira, para testar o 100/11 sozinha (so biblioteca padrao).

Escuta os 100/11 que o seu backend ENVIA e responde para o seu backend, como o Modulo 1 faria.

  --modo confirma   responde com o mesmo pacote e reconhecimento:true   (esperado: PARAMETRO_CONFIRMADO)
  --modo mudo       nao responde                                         (esperado: PARAMETRO_SEM_CONFIRMACAO)
  --modo errado     responde com OUTRO parametro                         (esperado: nao confirma o comando)
  --modo duplo      responde duas vezes                                  (esperado: 1 confirmacao + 1 sem comando pendente)
  --modo invalido   responde sem o campo reconhecimento                  (esperado: INVALIDO no diagnostico)

Uso local (backend com UDP_PORT=3333, UDP_BROADCAST_IP=127.0.0.1, UDP_TX_PORT=3334):
  python scripts\\modulo1_fake.py --listen-port 3334 --reply-port 3333 --modo confirma
"""
import argparse, json, socket, time

ap = argparse.ArgumentParser()
ap.add_argument("--listen-port", type=int, default=3334)
ap.add_argument("--reply-host", default="127.0.0.1")
ap.add_argument("--reply-port", type=int, default=3333)
ap.add_argument("--modo", choices=["confirma", "mudo", "errado", "duplo", "invalido"], default="confirma")
ap.add_argument("--atraso", type=float, default=0.3, help="segundos antes de responder")
ap.add_argument("--max", type=int, default=0, help="encerra depois de N comandos (0 = infinito)")
a = ap.parse_args()

rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
rx.bind(("127.0.0.1", a.listen_port))
tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print(f"Modulo 1 de mentira: escutando {a.listen_port}, responde para {a.reply_host}:{a.reply_port}, modo={a.modo}")
n = 0
while True:
    raw, _ = rx.recvfrom(65535)
    txt = raw.decode("utf-8", "replace")
    print(f"RECEBIDO: {txt}")
    try:
        p = json.loads(txt)
    except Exception:
        print("  -> nao e JSON, ignorado"); continue
    if p.get("URI") != "100/11":
        print("  -> nao e 100/11, ignorado"); continue
    if p.get("reconhecimento") is not False:
        print("  -> ATENCAO: o comando chegou SEM reconhecimento:false (isso quebraria o Modulo 1 real)")
    if a.modo != "mudo":
        r = dict(p)
        if a.modo == "errado":
            r["parametro"] = "outro_parametro"
        if a.modo == "invalido":
            r.pop("reconhecimento", None)
        else:
            r["reconhecimento"] = True
        time.sleep(a.atraso)
        out = json.dumps(r, separators=(",", ":")).encode()
        tx.sendto(out, (a.reply_host, a.reply_port))
        print(f"  -> respondi: {out.decode()}")
        if a.modo == "duplo":
            time.sleep(0.2); tx.sendto(out, (a.reply_host, a.reply_port)); print("  -> respondi de novo")
    else:
        print("  -> (modo mudo) nao respondi")
    n += 1
    if a.max and n >= a.max:
        break
