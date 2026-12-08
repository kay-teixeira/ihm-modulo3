# IHM Módulo 3

Supervisório (IHM) do sistema de tempo real: recebe datagramas UDP/JSON dos módulos de aquisição, proteção, filtragem, CEP e atuação (Módulos 1, 2, 4, 5 e 6), mantém o estado consolidado em memória, reflete as atualizações na interface web via WebSocket + REST sem bloquear a renderização e permite o envio remoto de comandos (`106/1` e `100/11`).

## Pré-requisitos

| Item    | Versão / notas                                                                                                                                                                                          |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SO      | Windows 11 + PowerShell (ou Linux/WSL2)                                                                                                                                                                 |
| Python  | **3.12** (ambiente virtual em `backend\.venv`)                                                                                                                                                          |
| Node.js | **LTS (20+)** (opcionalmente pode-se apontar para um binário portátil no `PATH` se o `npm` global estiver restrito)                                                                                     |
| Rede    | Rede IP local (testada no Wi-Fi da UFU e em loopback); porta UDP RX **3333** (ou **333** conforme `.env`), UDP TX configurável (`UDP_TX_PORT`, padrão igual a `UDP_PORT` ou `3334`) e API HTTP **8000** |

## Instalação

```powershell
# Na raiz do repositório
# Backend
python -m venv backend\.venv
backend\.venv\Scripts\python -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt

# Frontend
cd frontend
npm.cmd install
cd ..

# Ambiente
Copy-Item .env.example .env
# Ajuste UDP_PORT, UDP_TX_PORT, UDP_BROADCAST_IP, ENABLE_RESET, etc.
```

## Execução (UDP_PORT=3333)

**Terminal 1 — backend** (sempre `workers=1`, sem `--reload`):

```powershell
cd backend
$env:UDP_PORT="3333"
$env:ENABLE_RESET="true"   # necessário para e2e / POST /api/reset
$env:API_HOST="127.0.0.1"
$env:API_PORT="8000"
.\.venv\Scripts\python -m app
```

**Terminal 2 — frontend:**

```powershell
cd frontend
npm.cmd run dev
```

UI: `http://localhost:5173` (proxy `/api` e `/ws` → backend na porta `8000`).

Build de produção do frontend: `npm.cmd run build`.

### IP do Módulo 3 para os demais módulos

Consulte `GET /api/health` → campo `enderecos_locais_ipv4`. Informe um desses IPv4 (na rede local / Wi-Fi da UFU) e a porta UDP (`udp_port`) aos módulos emissores.

### Logs

JSON Lines no console e em `logs/ihm.jsonl` (rotativo 10 MB × 5), via `QueueHandler`/`QueueListener` (sem I/O de log nas threads RX/processadora). Cada datagrama **105/x** gera uma linha; URIs **99/x** e **104/1** geram no máximo 1 `INFO`/s.

## Simuladores e scripts UDP

Apenas biblioteca padrão Python. Estado de `id_alarme` do simulador do Módulo 5 em `scripts/.sim_state.json`.

```powershell
# Simulador Módulo 5 (porta de teste 3333)
backend\.venv\Scripts\python scripts\simulador_mod5.py --scenario abertura --port 3333 --assert

# Bateria E2E (backend em 3333 com ENABLE_RESET=true)
backend\.venv\Scripts\python scripts\e2e_check.py --port 3333 --api http://127.0.0.1:8000

# Verificação de eco/confirmação do comando 100/11
backend\.venv\Scripts\python scripts\verifica_100_11.py
```

| `--scenario` (`simulador_mod5.py`) | O que faz                                     |
| ---------------------------------- | --------------------------------------------- |
| `abertura`                         | 105/1 código 1, 3 cópias                      |
| `oscilacao`                        | 105/2                                         |
| `restabelecimento`                 | 105/1 código 0 (novo id)                      |
| `completo`                         | abertura → oscilação → restab → malformados   |
| `reabertura`                       | abertura → nova abertura → restab             |
| `outra_zona`                       | ZONA_SUL + oscilação 54502                    |
| `restab_orfao`                     | restab sem abertura                           |
| `fora_de_ordem`                    | restab antes da abertura                      |
| `perda_copias`                     | 1 e 2 cópias                                  |
| `malformados`                      | ≥14 payloads inválidos                        |
| `uris_tr03`                        | 99/1, 99/2, 102/1, 104/1, 106/2, 106/3        |
| `stress`                           | `--rate-pps` × `--duracao-s` (ex.: 5000 × 10) |

`--assert` imprime `PASS`/`FAIL` e sai com código `0`/`1`. O cenário `stress` reporta a **taxa efetiva** e falha se ficar abaixo de 90% da taxa solicitada.

## Tabela C-01…C-11 → testes

| ID    | Regra                                                           | Teste(s) |
| ----- | --------------------------------------------------------------- | -------- |
| C-01  | 105/1 código 1 → marcador + polígono                            | T01      |
| C-02  | Rajada de 3 cópias → 1× processado, 2 dups                      | T02      |
| C-03  | Restabelecimento → NORMALIZADO, sem polígono, sem novo marcador | T03      |
| C-04  | Restab sem abertura → sem fantasma                              | T04      |
| C-05  | Fora de ordem → sem polígono fantasma                           | T05      |
| C-06  | Reabertura → atualiza, sem marcador duplicado                   | T06      |
| C-07  | 105/2 só painel + SOE (sem mapa)                                | T07      |
| C-08  | Outras zonas / política                                         | T08      |
| C-09  | Malformados não derrubam o serviço                              | T09      |
| C-10  | URIs TR-03 e desconhecida                                       | T10      |
| C-11  | Extras ignorados; `uri` minúsculo                               | T11, T12 |
| RT2.1 | UDP não bloqueia HTTP/WS                                        | T15      |

Demais testes automatizados: T13 (WS sem perda), T14 (cliente lento 1013), T16 (ack), T17 (reset), T18 (percentis/deadline), T19 (UDP ocupada), T20–T30 (contratos JSON Schema, medição, proteção, filtragem, atuadores, comandos `106/1` e `100/11` e carga).

## Decisões assumidas (D1–D15)

| ID  | Decisão                                                                                                                            |
| --- | ---------------------------------------------------------------------------------------------------------------------------------- |
| D1  | Restabelecimento correlaciona por `area_afetada` (novo `id_alarme`).                                                               |
| D2  | Deduplicação por `id_alarme` (histórico limitado em memória com TTL).                                                              |
| D3  | Check + insert de dedup atômicos na thread processadora única.                                                                     |
| D4  | Marcador regional = centroide do polígono do payload.                                                                              |
| D5  | 105/2 **não** é desenhado no mapa — exibido no painel de Oscilações e no SOE.                                                      |
| D6  | `OUTRAS_ZONAS_POLITICA=log_only` (padrão): prioriza alertas visuais na `ZONA_LESTE` para evitar poluição visual no mapa.           |
| D7  | Mapa Leaflet com grade cartesiana offline embutida (sem dependência de tiles externos; servidor opcional via `VITE_MAP_TILE_URL`). |
| D8  | Persistência volátil em memória; `ihm.jsonl` não é recarregado no boot.                                                            |
| D9  | Porta UDP configurável via `.env` (`3333` para testes, `333` padrão em `Settings`, `0` para porta efêmera).                        |
| D10 | Ordenação por `id_alarme` por área (`OBSOLETO_FORA_DE_ORDEM`).                                                                     |
| D11 | `DEADLINE_ALARME_MS=500` adotado como referência configurável para monitoramento temporal (`violacoes_deadline`).                  |
| D12 | Sem estado “Módulo 5 offline”; exibe indicador de tempo desde o último pacote (`último 105/x há N s`).                             |
| D13 | Timestamps de origem exibidos como recebidos; latências medidas com relógio monotônico local.                                      |
| D14 | `reconhecido` separado de `estado`; o reconhecimento pelo operador não remove o polígono ativo.                                    |
| D15 | Um alerta REGIONAL ATIVO por `area_afetada`; reabertura atualiza o registro existente.                                             |

## Escopo e rastreabilidade TR-03

| Item TR-03 (Tabela 4.1)                                                         | Implementação final                                                                                                               |
| ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| **TS1** (gráficos de MUs / `99/1` e `99/2`)                                     | **Coberto** — cartões por MU com leituras por fase, destaque de discrepância e minigráfico SVG de tendência                       |
| **TS2** (alarmes `102/1`, filtragem `104/1`, mapa `105/1` e oscilações `105/2`) | **Coberto** — mapa interativo na Zona Leste, cálculo de taxa `eventos/s` (janela de 60 s) e painéis dedicados                     |
| **TS3** (atuação `106/1`, `106/2` e `106/3`)                                    | **Coberto** — diagrama unifilar simplificado, modal de confirmação, monitoramento de retorno e alerta de falha                    |
| **TS4** (parametrização `100/11`)                                               | **Coberto** — envio via `POST /api/comandos/medicao` (`reconhecimento: false`) e confirmação via retorno (`reconhecimento: true`) |
| **TS5** (JSON truncado / resiliência sob rajada)                                | **Coberto** — validação estrita com Pydantic v2, descarte de malformados (`inv`) e métricas p95                                   |

## Parâmetros de integração e configuração

| Tema                                     | Configuração na IHM                                                                                                                                                                  |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Portas UDP RX / TX                       | RX em `UDP_HOST:UDP_PORT` (`0.0.0.0:3333` nos testes); TX em `UDP_BROADCAST_IP:UDP_TX_PORT` (padrão igual a `UDP_PORT`, configurável para `3334` ou IP unicast).                     |
| Pacote `100/11`                          | Envio UDP com `{"URI":"100/11","idMU":...,"parametro":...,"valor":...,"reconhecimento":false}` e confirmação ao receber o mesmo par `(idMU, parametro)` com `"reconhecimento":true`. |
| Silêncio Módulo 4 (`104/1`)              | `MOD4_SILENCIO_S=2.0` para sinalizar perda de comunicação no painel de Filtragem.                                                                                                    |
| Silêncio atuadores (`106/2`)             | `ATUADOR_SILENCIO_S=10.0` para indicador de comunicação dos relés.                                                                                                                   |
| Timeout de comandos (`100/11` e `106/1`) | `CMD_CONFIRM_TIMEOUT_S=3.0` (transição para `SEM_CONFIRMACAO` se não houver retorno no prazo).                                                                                       |
| Associação `id_rele` ↔ `idMU`            | `backend/config/atuadores.json` (padrão `[{"id_rele":1,"idMU":1}]`).                                                                                                                 |
| Repetição de `102/1` `INICIO`            | Incrementa `repeticoes` no alerta `PROT-{idMU}`.                                                                                                                                     |

## Capacidade medida

Metas de latência (`health` p95 < 100 ms, `loop_lag_ms.p99` < 50 ms) são referências internas de desempenho utilizadas na verificação de carga (T15/T30).

| Pedido                | Resultado                                                                                                     |
| --------------------- | ------------------------------------------------------------------------------------------------------------- |
| **2.000 pps**         | **PASS** — 1999,7 pps; lag p99 25 ms; sem perda                                                               |
| **2.500 pps pedidos** | Simulador ~**1710–1770 pps**; sem perda; fila RX máx. 545; lag p99 25 ms (máx. 72 ms); `violacoes_deadline` 0 |
| **5.000 pps pedidos** | Simulador atingiu **2345 pps**; lag p99 57 ms; sem perda                                                      |

## Limitações conhecidas

- UDP sem autenticação/criptografia (TR-03 restrição 5).
- Sistema operacional de propósito geral (não determinístico) → requisitos temporais _soft/firm_ verificados por percentis (`p95`/`p99`), não por _deadline hard_.
- Os datagramas `105/x` compartilham a fila FIFO de recepção com a telemetria `99/x`; sob carga intensa o caminho `rx → WS` chegou a 233 ms (p95).
- Em 5.000 pps solicitados no Windows, o simulador fica limitado pela granularidade de temporização do SO (~2345 pps efetivos).

## Testes rápidos

```powershell
# Backend
cd backend
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m mypy app
.\.venv\Scripts\python -m pytest -q

# Frontend
cd ..\frontend
npm.cmd run gen:types
npm.cmd run typecheck
npm.cmd test
npm.cmd run build

# E2E (backend já em execução na porta UDP 3333)
cd ..
backend\.venv\Scripts\python scripts\e2e_check.py --port 3333 --api http://127.0.0.1:8000
```
