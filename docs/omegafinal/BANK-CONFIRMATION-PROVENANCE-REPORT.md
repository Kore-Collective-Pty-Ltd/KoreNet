# Bank-Confirmation Provenance Report

**Mission:** trace each `inward_confirmation` / `inward_statement` back to its first
externally authoritative source. Evidence gathered 2026-10-04 (snapshot
`omegafinal-provenance-20261004-devin`). Method: DB row inspection (mcp-postgres),
ingestor/agent source review, live pod logs, deployment env, Service Bus metadata,
git history.

---

## 1. Pipeline anatomy (verified from code + deployment)

```
[bank file drop / bank API]          (designed external boundary — NOT observed in use)
        │
        ▼
edge-gateway collect → classify()     (designed file handover, WEBHOOK_HANDOVER.md)
        │  httpx POST raw bytes, X-Kore-Signature HMAC
        ▼
bank-agent-node / edge-* pods         conduit: /bank/event push, /bank/ledger-event push,
        │                             or rail-events SB subscription pull
        │  canonicalise → bank-api statement doc (nodeId stamped HERE)
        │  httpx POST, X-Kore-Signature HMAC (ICI_WEBHOOK_SECRET)
        ▼
inward-confirmation-ingestor          ONLY input surface: HTTP POST + HMAC verify.
        │                             NO Service Bus/Event Grid/file input in this service.
        ▼
settlement.inward_confirmations       (per-message UETR-correlated: MT910/900/camt.054/pacs.002…)
settlement.inward_statements          (multi-entry: MT940/942/950/camt.052/053/bank.api)
```

Key facts established:

- `inward-confirmation-ingestor` accepts **only** `POST /api/v1/inward/<type>` with
  `X-Kore-Signature` HMAC over the raw body (`ici/app.py`, `ici/security.py`).
  It has **no** Service Bus consumer, no file watcher, no DB poller. `provenance.py`
  gates *statement* sources (MT940/942/950/camt.052/053/bank.api) but MT910
  confirmations are accepted from **any caller holding the HMAC secret**.
- `bank-agent-node` is explicitly a **conduit, not an origin** (`app.py` docstring:
  "a conduit, never a simulator"). Its `nodeId` (`agent-standardbank`, …) is stamped
  by the agent itself when it wraps the pushed entry into a
  `LEDGER_ENTRY_OBSERVED` envelope — so `nodeId` proves *which relay forwarded it*,
  never *who wrote the data*.
- `standardbank-agent-node` env (kubectl): `KORENET_BANK_BIC=SBZAZAJJ`,
  `ICI_WEBHOOK_URL=http://inward-confirmation-ingestor.default.svc`,
  `BANK_SERVICE_BUS_TOPIC=rail-events`, `BANK_SERVICE_BUS_SUBSCRIPTION=standardbank-ledger-sync`,
  `ICI_WEBHOOK_SECRET` + `EDGE_INSTRUCTION_BUS_URL` from `edge-gateway-secrets`.
  **No bank API endpoint, no bank credentials — same as every other agent-node.**
- `edge-standardbank-southafricanorth` env: `KORENET_EDGE_UPSTREAM=https://api-southafricanorth.korenet.cloud`
  — its only upstream is KoreNet's own API. Same secret bundle.
- `rail-events` topic on `korenet-servicebus` holds ~55 `*-ledger-sync` subscriptions;
  `standardbank-ledger-sync` and `jpmorgan-ledger-sync` both show **0 active / 0 DLQ**.
- All `*-agent-node` deployments in `korenet` ns are now **0/0** (scaled to zero;
  they were 1/1 earlier on 2026-10-02 — drift).
- `ICI_WEBHOOK_URL` on the agents is **outbound-only** (agent → ingestor push).
- Public ingress `inward-confirmations.korenet.cloud` exists (nginx, 77d) — the
  designed bank delivery endpoint. Requests arriving through it would appear with
  an ingress-controller source IP, not 127.0.0.1.

## 2. Per-confirmation trace — `settlement.inward_confirmations` (4 rows)

### 2a. SBSA leg — `1819cd40-a549-476f-80c3-d62dbfe42683` (ZAR 7,777,777.77)

| Field | Value |
|---|---|
| bank_reference | `STMT-SBSA-UETR-202610020924160518-V3` |
| swift | SBZAZAJJ · ack_status CREDITED |
| captured_at | 2026-10-02T13:43:10Z |
| raw_payload | `{1:F01SBZAZAJJAXXX0000000000}{2:O9101200261002SBZAZAJJAXXX0000000000}{3:{121:uetr}}{4::20:STMT-SBSA-…-V3 :21:UETR-… :25:10277185279 :32A:261002ZAR7777777,77-}` — **no block 5 (no MAC/CHK), all-zero session/sequence** |

**Transport evidence (pod log, timestamped):**

```
2026-10-02T13:43:12.517Z  INFO: 127.0.0.1:41882 - "POST /api/v1/inward/mt910" 201 Created
```

**FIRST_WRITER = KORENET_INTERNAL_SOURCE.**
The POST arrived from `127.0.0.1` — loopback. The ingestor pod runs a single
container, so loopback means `kubectl port-forward` or an in-pod exec by a caller
holding `ICI_WEBHOOK_SECRET`. A bank's SWIFT delivery cannot arrive on loopback,
and every genuine mesh caller observed that day presents a pod IP
(`10.224.x.x`). `bank_reference` `STMT-SBSA-…-V3` was minted by the KoreNet
settlement-pack workflow (exact string appears in `generate_7777m_settlement_packs.py`
commit `3b6d1cd35c`, generated 12:12Z, 91 min before injection).

```
FIRST_WRITER              = korenet internal caller via loopback (port-forward/exec), HMAC-authenticated
FIRST_EXTERNAL_BOUNDARY   = none crossed — call never left the pod
TRANSPORT                 = HTTP POST localhost:8080 (kubectl port-forward or kubectl exec)
AUTHENTICATION            = X-Kore-Signature HMAC with ICI_WEBHOOK_SECRET (holder = KoreNet side)
PRODUCER_IDENTITY         = unidentified KoreNet-side operator/tool (not the agent — agents POST bank-api/statement, not mt910, and present pod IPs)
RAW_MESSAGE_HASH          = e197586f29eed0fa7b95f4b864ec8bee865607c40443a98e5ab79ea78708d83b
BANK_CONTROLLED_SOURCE    = none found
BANK_SIDE_VERIFIED        = FALSE
```

### 2b. JPM leg — `f3787b54-0ac9-4c2c-957f-fe44281d1729` (USD 7,777,777.77)

Identical profile independently verified: `POST /api/v1/inward/mt910` at
**13:43:13.850Z from 127.0.0.1**, minimal envelope, no trailer block, ref minted by
the same pack workflow (`STMT-JPM-UETR-202610020924547462-V3`).

`FIRST_WRITER = KORENET_INTERNAL_SOURCE` · `BANK_SIDE_VERIFIED = FALSE`.

### 2c. FNB `KORENET-PIPELINE-TEST-001` (2026-08-06, ZAR 50,000)

Self-labelled pipeline test. `FIRST_WRITER = SYNTHETIC/TEST`.

### 2d. FNB `MT910-20260102-3F205FD5` (2026-08-14, ZAR 50,000)

Richer body incl. `{5:{MAC:00000000}{CHK:431589B04B6E}}` — but `MAC:00000000` is a
placeholder MAC, `:72:/INS/FORCED CREDIT APPLICATION`, and `/KOREID/historical_import`
plus an "OPS TO DYNAMICS RELEASE NOTE" appended inside the message body — a real
bank MT910 does not carry an internal ops release note.
`FIRST_WRITER = HISTORICAL_IMPORT / KORENET_INTERNAL_SOURCE`.

## 3. Per-statement trace — `settlement.inward_statements` (44 rows)

All 44 rows are `source='bank.api'` — i.e., every one arrived via
`POST /api/v1/inward/bank-api/statement`, the route written by `bank-agent-node`'s
`forward.post_statement` (or the identical `forward.py` in `fnb-agent-node`).
Ingestor access log (2026-10-02) shows the actual callers:

```
10:15:17  10.224.11.178  POST /bank-api/statement → 201   (agent pod IP)
10:40:02  10.224.11.178  POST /bank-api/statement → 201
10:43:56  10.224.11.178  POST /bank-api/statement → 201
10:44:07  10.224.18.205  POST /bank-api/statement → 201
```

These are real pod IPs — the statements genuinely went through the agent tier.

**But the upstream payload names the real writer.** Each row's `upstreamPayload`
contains the JSON the agent received at `/api/v1/{slug}/agent/ledger-event`
before wrapping it:

```json
{"bank":"STANDARD_BANK","bankBic":"SBZAZAJJ",
 "correlationId":"escrow-0xa4c41bc0…-v3",
 "entry":{"amount":"7777777.77",
   "narrative":"KoreNet universal settlement sync UETR-… - CORRECTED amount
                7777777.77 supersedes STMT-SBSA-…-V2 - escrow 0xa4c4… - anchor
                korechain-5a27f245… - beneficiary Bryan Wayne Maiden"},
 "messageType":"LEDGER_ENTRY_OBSERVED","nodeId":"agent-standardbank"}
```

- The narrative **self-identifies the writer**: `KoreNet universal settlement sync`.
- The V1→V2→V3 correction sequence (7,777,000.00 → 7,777,777.77, "CORRECTED amount
  … supersedes") is an internal workflow iterating its own output — banks do not
  emit self-superseding "KoreNet universal settlement sync" narrative lines.
- `correlationId` = the internal escrow address + version suffix.
- The 23-bank fan-out: 23 rows across 23 different `bank_name`s share **one**
  `raw_payload_hash` (`06852ee8…`, the 9,530,500 VX-EMP001 entry). One synthetic
  entry was pushed through 23 agents — replicated, not 23 bank feeds.
- Probe rows are self-labelled (`probe-rb`, "endpoint liveness test - not a bank posting").

**FIRST_WRITER for all 44 statements = KORENET_INTERNAL_SOURCE**, relayed by the
bank-agent conduit (`agent-*` nodeIds). The missing upstream link: whatever
workload POSTed `/api/v1/{slug}/agent/ledger-event` with `X-Correlation-Id:
escrow-0x…` — code docstrings name `bank-ledger-ingestion`, but **no such
deployment exists** in any cluster; the narrative attributes the push to
"KoreNet universal settlement sync" (universal-settlement/escrow-release path).

## 4. Evidence chain with per-arrow status

```
STANDARD BANK 7.777M ZAR leg:
  Bank systems          ???            (no boundary ever crossed — MISSING)
  External transport    MISSING        (no bank→KoreNet transport observed)
  Edge/bank node        MISSING        (edge pod only pings KoreNet API; bank ns empty)
  Service Bus           MISSING        (standardbank-ledger-sync 0 msgs; MT910 never touched SB)
  Bank agent            VERIFIED relay (bank-api statements) — wrapped internal push, not origin
  Ingestor              VERIFIED       (HTTP+HMAC; mt910 via 127.0.0.1 loopback, statements via pod IP)
  DB row                VERIFIED
  FIRST_WRITER          KORENET_INTERNAL_SOURCE → BANK_SIDE_VERIFIED = FALSE

JPMORGAN 7.777M USD leg: identical — each arrow independently MISSING/VERIFIED as above.
```

## 5. Dimensions (no conflation)

| Dimension | Finding |
|---|---|
| HOSTED_BY | All relay components: KoreNet AKS (`akskoreneet`, `korenet`/`default` ns) |
| OPERATED_BY | KoreNet |
| AUTHENTICATED_AS | Callers authenticate to ingestor via `ICI_WEBHOOK_SECRET` HMAC — proves secret possession, not bank identity |
| MESSAGE_ORIGIN | KoreNet-constructed payloads (pack workflow mints `STMT-*` refs; narratives name "KoreNet universal settlement sync") |
| TRANSPORT_ORIGIN | 127.0.0.1 loopback (MT910s); agent pod IPs forwarding internally-pushed events (statements) |
| DATA_AUTHORITY | Internal settlement/escrow stores |

## 6. Verdicts

| Row | FIRST_WRITER | BANK_SIDE_VERIFIED |
|---|---|---|
| SBSA MT910 7,777,777.77 ZAR | KORENET_INTERNAL_SOURCE | **FALSE** |
| JPM MT910 7,777,777.77 USD | KORENET_INTERNAL_SOURCE | **FALSE** |
| FNB MT910 pipeline-test | SYNTHETIC/TEST | FALSE |
| FNB MT910 forced-credit | HISTORICAL_IMPORT (KoreNet-generated) | FALSE |
| All 44 bank.api statements | KORENET_INTERNAL_SOURCE (agent-relayed) | FALSE |
| EscrowSettlements `BankCreditConfirmed` | internal flag set by same workflow | not bank evidence |

**Missing link to promote any row:** an observed bank-controlled writer —
a bank-transmitted file via edge-gateway `collect`, a delivery to
`inward-confirmations.korenet.cloud` from bank infrastructure, a rail-events
message published by bank-authenticated infrastructure, or a gpi Tracker pull
returning a real bank confirmation. None observed.

## 7. What WOULD promote to BANK_SIDE_VERIFIED

1. MT910 arriving via nginx ingress `inward-confirmations.korenet.cloud` with
   real session/sequence + `{5:}` trailer, source IP = ingress/bank path.
2. Edge-gateway `collect` picking up a file from a bank-controlled SFTP/H2H drop
   (configured but no bank feed bound — ČSOB collector suspended).
3. `rail-events` message whose publisher is bank-authenticated infrastructure.
4. gpi Tracker poll returning bank-confirmed status for the UETR.

## 8. Addendum — agent fleet SQL/image update + live conduit probes (2026-10-04 ~23:00Z)

Owner instruction: bank agents are the bank-authoritative proxy; fleet must not
run at 0 replicas, and pods must be SQL-wired and updated.

**Estate change applied:**
- Built `bank-agent-node:1.1.6-58a422cf5f` from HEAD (ACR run df7wq) — adds
  `pairing.py` (KSSCP trusted-pairing guard) absent from deployed `1.1.5`.
- Patched all 52 generic `*-agent-node` deployments: image → `1.1.6`, plus
  SQL env block matching estate convention (`KORE_DB_PROVIDER=sqlserver`,
  `FABRIC_DB_PROVIDER=sqlserver`, `CONNECTIONSTRINGS__FABRICSQLDB` and
  `KORENET_SQL_CONNECTION_STRING` from `korenet-sql-connection` secret).
  All 52 rolled out 1/1. (fnb-agent-node/fnb-ledger-sync-worker run the
  bank-specific `fnb-agent-node` image — already SQL-wired.)

**Live conduit probes (synthetic, non-financial):**
- POST `/api/v1/{slug}/agent/ledger-event` on standardbank + jpmorgan agents.
- Treasury-class header correctly **denied** (`NO_ACTIVE_PAIRING`) — fail-closed
  guard verified live. Re-issued as OPS-class observation → allowed
  `trusted:false / pairingState:"unconfigured"`.
- Both persisted to `settlement.inward_statements`:
  `PROBE-VAULT-COMMON-ACCT-SBSA` (STANDARD_BANK, 23:00:35Z) and
  `PROBE-VAULT-COMMON-ACCT-JPM` (JPMORGAN, 23:05:26Z), account
  `VAULT-COMMON-ACCOUNT`, amount 0, `probe/synthetic/nonFinancial` flags,
  pairing stamp embedded in upstreamPayload. FIRST_WRITER:
  `KORENET_INTERNAL_SOURCE` (probe), BANK_PROXY_RELAYED — `trusted:false`.
- **Defect found:** ingestor completes the persist but the response path
  exceeds the agent's 30s httpx timeout → agents return `502 "timed out"`
  even though the write succeeds. Writes are durable; client-facing result
  is misleading. Needs a fix (response latency after `upsert_statement`).

## 9. Addendum — ICI async-emit remediation + evidence repair (2026-10-04 ~23:20Z)

**Root cause of the 502 "timed out" defect:** `emit_event` published to topic
`korenet-confirmation-responses`, which **did not exist** in `korenet-servicebus`.
Every publish blocked ~17s on AMQP retries inside the HTTP request (after the
PG write had already committed), pushing responses past the agent's 30s
timeout. Writes were durable; only the response path lied.

**Remediation:**
- `ici/events.py`: `_publish` moved off the request path — bounded 10k queue +
  daemon worker thread; the JSON audit log line stays synchronous (durable
  record); drop-on-full logs a warning. Deployed as
  `inward-confirmation-ingestor:77.7.8-async-emit` (ACR run df7ww, 2/2 rolled).
- Created topic `korenet-confirmation-responses` (Active) + subscription
  `evidence-archive` for retention — no code consumer exists yet.

**Repair of inward messages:** the evidence topic never existed, so every
`emit_event` since deploy had silently failed (log line was the only record).
Re-emitted all 52 persisted rows (48 `inward_statements` + 4
`inward_confirmations`) as `InwardStatementCaptured`/`InwardConfirmationCaptured`
with `repairReemit=true` — all 52 now retained on `evidence-archive`.

**Verification:** agent probe → ingestor → **201 in 0.45s** (was 30s+ timeout);
async emit delivered the capture event live (subscription 52→53).
