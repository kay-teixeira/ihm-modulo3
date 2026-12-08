import argparse, json, socket, time
from datetime import datetime, timezone

ap = argparse.ArgumentParser(description="Simula o Modulo 4 (104/1 a cada 0,5 s) com contador acumulado")
ap.add_argument("--port", type=int, default=3333)
ap.add_argument("--mus", type=int, default=1, help="quantidade de MUs")
ap.add_argument("--rate", type=float, default=20.0, help="eventos/s por MU")
ap.add_argument("--duracao", type=float, default=30.0, help="segundos")
ap.add_argument("--reset-em", type=float, default=0.0, help="zera o contador neste segundo (0 = nunca)")
ap.add_argument("--pausa-em", type=float, default=0.0, help="para de enviar neste segundo por 6 s (0 = nunca)")
a = ap.parse_args()

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
tot = {i: 0 for i in range(1, a.mus + 1)}
t0 = time.perf_counter()
resetou = pausou = False
print(f"MUs={a.mus} taxa={a.rate}/s por MU duracao={a.duracao}s porta={a.port}")
while True:
    t = time.perf_counter() - t0
    if t > a.duracao:
        break
    if a.reset_em and not resetou and t >= a.reset_em:
        tot = {i: 0 for i in tot}
        resetou = True
        print(f"[{t:5.1f}s] contador ZERADO")
    if a.pausa_em and not pausou and t >= a.pausa_em:
        pausou = True
        print(f"[{t:5.1f}s] pausa de 6 s (sem 104/1)")
        time.sleep(6)
        continue
    for i in tot:
        tot[i] += int(round(a.rate * 0.5))
    pkt = {
        "URI": "104/1",
        "eventos_total": sum(tot.values()),
        "eventos_por_mu": [{"idMU": i, "qtd": q} for i, q in tot.items()],
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    s.sendto(json.dumps(pkt).encode(), ("127.0.0.1", a.port))
    time.sleep(0.5)
print("fim")
