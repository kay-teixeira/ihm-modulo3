# IHM Módulo 3

Supervisório (IHM) do sistema de tempo real: recebe alarmes UDP/JSON do Motor CEP 5a (Módulo 5), mantém estado em memória e reflete na UI via WebSocket + REST, sem bloquear a interface.

## Pré-requisitos (máquina nova)

| Item | Versão / notas |
|------|----------------|
| SO | Windows 11 + PowerShell |
| Python | **3.12** (venv em `backend\.venv`) |
| Node.js | **LTS** (20+); neste repo há Node portátil em `tools\node-v22.16.0-win-x64` se o npm do sistema estiver bloqueado |
| Rede | Porta UDP **333** (produção) ou **3333** (testes sem privilégio); API HTTP **8000** |

## Instalação

```powershell
cd C:\Projetos\ihm-modulo3

# Backend
backend\.venv\Scripts\python -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt

# Frontend (Node no PATH; se precisar do portátil:)
$env:Path = "$PWD\tools\node-v22.16.0-win-x64;$env:Path"
cd frontend
npm.cmd install
cd ..

# Ambiente
Copy-Item .env.example .env
# Ajuste UDP_PORT, ENABLE_RESET, etc.
```

## Execução (UDP_PORT=3333)

**Terminal 1 — backend** (sempre `workers=1`, sem `--reload`):

```powershell
cd C:\Projetos\ihm-modulo3\backend
$env:UDP_PORT="3333"
$env:ENABLE_RESET="true"   # necessário para e2e / POST /api/reset
$env:API_HOST="127.0.0.1"
$env:API_PORT="8000"
.\.venv\Scripts\python -m app
```

**Terminal 2 — frontend:**

```powershell
cd C:\Projetos\ihm-modulo3
$env:Path = "$PWD\tools\node-v22.16.0-win-x64;$env:Path"
cd frontend
npm.cmd run dev
```

UI: `http://localhost:5173` (proxy `/api` e `/ws` → backend).

Build de produção do frontend: `npm.cmd run build`.

### IP do Módulo 3 para o 5a

Consulte `GET /api/health` → campo `enderecos_locais_ipv4`. Informe um desses IPv4 e a porta UDP (`udp_port`) ao Módulo 5.

### Logs

JSON Lines no console e em `logs/ihm.jsonl` (rotativo 10 MB × 5), via `QueueHandler`/`QueueListener` (sem I/O de log nas threads RX/processadora). Cada datagrama **105/x** gera uma linha; URIs **99/x** e **104/1** no máximo 1 INFO/s.

## Simulador UDP

Apenas biblioteca padrão. Estado de `id_alarme` em `scripts/.sim_state.json`.

```powershell
# Porta de teste
backend\.venv\Scripts\python scripts\simulador_mod5.py --scenario abertura --port 3333 --assert

# Porta padrão do 5a
backend\.venv\Scripts\python scripts\simulador_mod5.py --scenario abertura --port 333 --assert

# Bateria e2e (backend em 3333 com ENABLE_RESET=true)
backend\.venv\Scripts\python scripts\e2e_check.py --port 3333 --api http://127.0.0.1:8000
```

| `--scenario` | O que faz |
|--------------|-----------|
| `abertura` | 105/1 código 1, 3 cópias |
| `oscilacao` | 105/2 |
| `restabelecimento` | 105/1 código 0 (novo id) |
| `completo` | abertura → oscilação → restab → malformados |
| `reabertura` | abertura → nova abertura → restab |
| `outra_zona` | ZONA_SUL + oscilação 54502 |
| `restab_orfao` | restab sem abertura |
| `fora_de_ordem` | restab antes da abertura |
| `perda_copias` | 1 e 2 cópias |
| `malformados` | ≥14 payloads inválidos |
| `uris_tr03` | 99/1, 99/2, 102/1, 104/1, 106/2, 106/3 |
| `stress` | `--rate-pps` × `--duracao-s` (ex.: 5000 × 10) |

`--assert` imprime PASS/FAIL e sai com código 0/1. Stress reporta a **taxa efetiva** e falha se &lt; 90% da pedida.

## Tabela C-01…C-11 → testes

| ID | Regra | Teste(s) |
|----|-------|----------|
| C-01 | 105/1 código 1 → marcador + polígono | T01 |
| C-02 | Rajada de 3 cópias → 1× processado, 2 dups | T02 |
| C-03 | Restabelecimento → NORMALIZADO, sem polígono, sem novo marcador | T03 |
| C-04 | Restab sem abertura → sem fantasma | T04 |
| C-05 | Fora de ordem → sem polígono fantasma | T05 |
| C-06 | Reabertura → atualiza, sem marcador duplicado | T06 |
| C-07 | 105/2 só painel + SOE (sem mapa) | T07 |
| C-08 | Outras zonas / política | T08 |
| C-09 | Malformados não derrubam o serviço | T09 |
| C-10 | URIs TR-03 e desconhecida | T10 |
| C-11 | Extras ignorados; `uri` minúsculo | T11, T12 |
| RT2.1 | UDP não bloqueia HTTP/WS | T15 |

Demais: T13 (WS sem perda), T14 (cliente lento 1013), T16 (ack), T17 (reset), T18 (percentis/deadline), T19 (UDP ocupada), T20 (contratos).

## Decisões assumidas (D1–D15)

| ID | Decisão |
|----|---------|
| D1 | Restabelecimento correlaciona por `area_afetada` (novo `id_alarme`). |
| D2 | Deduplicação por `id_alarme` (histórico limitado, sem janela curta). |
| D3 | Check + insert de dedup atômicos na processadora única. |
| D4 | Marcador regional = centroide do polígono do payload. |
| D5 | 105/2 **não** no mapa — só SOE + painel de Oscilações. |
| D6 | `OUTRAS_ZONAS_POLITICA=log_only` (padrão): sem desenhar / sem listar 105/2 no painel principal. |
| D7 | Mapa offline por padrão (sem tiles externos). |
| D8 | Persistência volátil; JSONL não é recarregado. |
| D9 | UDP 333 (padrão) / 3333 (testes); `UDP_PORT=0` efêmera. |
| D10 | Ordenação por `id_alarme` por área (`OBSOLETO_FORA_DE_ORDEM`). |
| D11 | `DEADLINE_ALARME_MS=500` — **a definir com o professor**. |
| D12 | Sem “Módulo 5 offline”; só “último 105/x há N s”. |
| D13 | Timestamps de origem exibidos como recebidos; latências com relógio monotônico. |
| D14 | `reconhecido` separado de `estado`; ack não remove polígono. |
| D15 | Um REGIONAL ATIVO por `area_afetada`; reabertura atualiza. |

## Escopo e rastreabilidade TR-03

| Item TR-03 (Tabela 4.1) | Nesta entrega |
|-------------------------|---------------|
| **TS2** (parte 105/1 — polígono no mapa) | **Coberto** (parcial) |
| **TS5** (JSON truncado / resiliência) | **Coberto** |
| **TS1** (gráficos de MUs / 99/x) | **Coberto** (painel + SVG corrente RMS) |
| **TS2** (parte 102/1 e 104/1 UI) | **Coberto** (proteção + filtragem) |
| **TS3** (atuação 106/1/106/2/106/3) | **Coberto** (comando, estado, falha, unifilar mínimo) |
| **TS4** (parametrização 100/11) | **Coberto** (**formato provisório**) |

O mapa permanece exclusivo do Módulo 5 (105/x). Medição, proteção, filtragem e atuadores ficam em painéis laterais; 100/11 está rotulado como formato provisório até o grupo confirmar o JSON.

## Pontos a confirmar com o grupo

| Tema | Situação nesta IHM |
|------|--------------------|
| Porta UDP do Módulo 6 | Configurável (`UDP_PORT` / `UDP_TX_PORT`); TR-04 cita 333; RI-04 ainda “a definir”. |
| JSON do 100/11 | Corpo provisório `{URI,idMU,parametro,valor}` — sem `reconhecimento`. |
| `T_status` (106/2 periódico) | Assumido via `ATUADOR_SILENCIO_S=10` para indicador de comunicação. |
| `T_conf` (confirmação de comando) | Assumido `CMD_CONFIRM_TIMEOUT_S=3`. |
| Associação `id_rele` ↔ `idMU` | `backend/config/atuadores.json` (padrão `[{id_rele:1,idMU:1}]`). |
| Repetição de 102/1 `INICIO` | Incrementa `repeticoes` no alerta `PROT-{idMU}`. |
| Broadcast vs IP direto | Envio usa `UDP_BROADCAST_IP` (padrão `255.255.255.255`); receptor em `0.0.0.0` para receber da rede. |

## Capacidade medida

Metas de latência (`health` p95 &lt; 100 ms, `loop_lag_ms.p99` &lt; 50 ms) são **não oficiais** (úteis para T15/README).

| Pedido | Resultado |
|--------|-----------|
| **2.000 pps** | **PASS** — 1999,7 pps; lag p99 25 ms; sem perda |
| **2.500 pps pedidos** | Simulador ~**1710–1770 pps**; sem perda; fila RX máx. 545; lag p99 25 ms (máx. 72 ms); `violacoes_deadline` 0 |
| **5.000 pps pedidos** | Simulador atingiu **2345 pps**; lag p99 57 ms; sem perda |

O limite observado nestes números é o **simulador** (ritmo por tick no Windows), não necessariamente o backend.

## Limitações conhecidas

- UDP sem autenticação (TR-03 restrição 5).
- SO não determinístico → requisitos soft/firm verificados por **percentis**, não por deadline hard.
- Os **105/x compartilham a fila FIFO** com a telemetria **99/x**; sob carga o caminho rx→WS chegou a **233 ms (p95)**. Melhoria futura: fila prioritária para 105/x.
- Em 5.000 pps pedidos, o simulador não sustenta a taxa nominal no Windows; o `--assert` de stress exige ≥ 90% da taxa pedida e imprime a taxa efetiva.

## Testes rápidos

```powershell
# Backend
cd backend
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m mypy app
.\.venv\Scripts\python -m pytest -q

# Frontend
cd ..\frontend
$env:Path = "$PWD\..\tools\node-v22.16.0-win-x64;$env:Path"
npm.cmd run gen:types
npm.cmd run typecheck
npm.cmd test
npm.cmd run build

# E2E (backend já em UDP 3333)
cd ..
backend\.venv\Scripts\python scripts\e2e_check.py --port 3333 --api http://127.0.0.1:8000
```
