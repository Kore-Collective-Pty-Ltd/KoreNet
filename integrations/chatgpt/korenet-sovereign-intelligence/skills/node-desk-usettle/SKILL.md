---
name: node-desk-usettle
description: USettle Node Desk — USETTL consortium membership (banks as members), members-only desk crossings, and delegated calls to KoreNet Sovereign Intelligence, the fleet control plane, and the Teams app. Use for USettle/USETTL membership checks, member manifest reads, desk crossings, and sovereign-linked settlement operations.
---

> ChatGPT note: use the Entra-authenticated KoreNet connection (servers `korenet-sovereign`, `node-desk`, `payroll`, `sovereign-bridge`, `mcp-hub` — all the same governed edge `https://mcp-sovereign-entra.korenet.cloud/mcp`). Only tools returned by `tools/list` exist on this connection; state-changing and financial-execution tools stay policy-gated.


# USettle Node Desk

Surface: `nodedesk.*` tools on the KoreNet Sovereign Intelligence gateway
(`https://mcp-sovereign.korenet.cloud` — MCP at `/mcp`, REST at `/tool/<name>`).
The USETTL registry is the signed pairing-manifest set
(`config/usettl/pairing-manifests`, bundled with the gateway image):
bangladesh-bank, bank-of-ceylon-london, dev-bank-maldives,
global-bank-commerce, standardbank.

## Provenance — same taxonomy as korenet-sovereign
Every response carries a provenance envelope. Surface it verbatim:
- LOCAL_IMPLEMENTATION — Node Desk registry/crossing records
- AUTHORIZED_DELEGATE — sovereign gateway / control plane / Teams relay
- UNAVAILABLE — honest non-claim; never fabricate a link status

## Tool map (nodedesk.*)
- `nodedesk.status` — module + link status
- `nodedesk.usettl_members` / `nodedesk.usettl_member` — membership reads
- `nodedesk.usettl_admit` — approve an admission (STATE-CHANGING; exact phrase `CONFIRM USETTL ADMISSION: <bankNodeId>`); membership activates only when a signed manifest lands in the registry
- `nodedesk.usettl_revoke` — revoke membership (STATE-CHANGING; exact phrase `CONFIRM USETTL REVOCATION: <bankNodeId>`); revoked members are blocked from new and open crossings
- `nodedesk.crossing_create` — open a members-only desk crossing (STATE-CHANGING; exact phrase `CONFIRM NODE DESK CROSSING: <reference>`)
- `nodedesk.crossing_match` — OPEN→MATCHED (exact phrase `CONFIRM NODE DESK MATCH: <crossingId>`)
- `nodedesk.crossing_settle` — MATCHED→SETTLED, final (exact phrase `CONFIRM NODE DESK SETTLE: <crossingId>`)
- `nodedesk.crossing_reject` — OPEN/MATCHED→REJECTED (exact phrase `CONFIRM NODE DESK REJECT: <crossingId>`)
- `nodedesk.crossing_status` / `nodedesk.crossings_list` — crossing reads
- `nodedesk.member_flags` / `nodedesk.member_flags_set` — ledger capability flags per member (flags_set is STATE-CHANGING; exact phrase `CONFIRM MEMBER FLAGS: <bankNodeId>`)
- `nodedesk.ledger_read` — member settlement ledger (requires `readLedger` flag)
- `nodedesk.ledger_post` — manual ledger entry (requires `postToLedger`; exact phrase `CONFIRM LEDGER POST: <reference>`)
- `nodedesk.ledger_sync` — sync settled entries to a peer member (requires `syncLedger` on both + `postToLedger` on peer; exact phrase `CONFIRM LEDGER SYNC: <bankNodeId>`)
- `nodedesk.settlement_modes` — list settlement modes and posting rules
- `nodedesk.bank_post` — post to a member bank's external ledger endpoint (`postingEndpoint` + `postingAuthEnv` on the member; falls back to `BANK_POST_FLEET_TARGET` via `korenet.mcp_invoke`; honest UNAVAILABLE when neither exists). Requires `postToLedger`; exact phrase `CONFIRM BANK POST: <reference>`
- `nodedesk.settlement_propose` — governed runbook proposal via the fleet settlement service (`RB-SETTLEMENT-RETRY-001` / `RB-RECONCILIATION-FORCE-001` / `RB-EXCEPTION-CLEAR-001`; returns phrase, does not execute). Exact phrase `CONFIRM SETTLEMENT PROPOSE: <runbookId>`
- `nodedesk.verdict_record` / `nodedesk.verdicts_list` — Iron Sheikh adjudication records (append-only)
- `nodedesk.audit_log` — append-only desk audit trail (admissions, revocations, transitions, gate rejections)
- `nodedesk.sovereign_status` / `nodedesk.sovereign_call` — link + delegation to KoreNet Sovereign Intelligence
- `nodedesk.controlplane_call` — fleet control-plane delegation
- `nodedesk.teams_notify` — post to the Teams app webhook (UNAVAILABLE unless configured)

## Gates
State-changing tools require the exact confirmation phrase — never weaken,
never retry with a paraphrase. Crossings are members-only: both banks must
be USETTL members in good standing (not REVOKED). Valid transitions:
OPEN→MATCHED→SETTLED, or OPEN/MATCHED→REJECTED. SETTLED is final. Every
state change — and every rejected gate — writes to the audit trail.

## Settlement modes & ledgers
Crossings carry `settlementMode`: `unified` (net member ledger), `slt`
(shared-ledger settlement), or `dlt-broadcast` (member ledgers + broadcast
ledger). On settle, the desk autonomously posts each counterparty's side —
DEBIT to fromBank, CREDIT to toBank — to that member's ledger **only if its
`postToLedger` flag is enabled** (fail-closed default: off). Reads require
`readLedger` (default on); sync requires `syncLedger` on both members.
Manual posting is separately gated by `CONFIRM LEDGER POST: <reference>`.

## Bank-side posting
Local member ledgers are the desk record — real bank-core posting requires
a `postingEndpoint` on the member's registry entry or manifest (token via
the env var named by `postingAuthEnv`, never in files). On settle,
`autonomousBankPost` attempts every posted member that has an endpoint —
best-effort, audited (`BANK_POST_AUTO`), never blocks the settle. Without
an endpoint, `nodedesk.bank_post` falls back to `BANK_POST_FLEET_TARGET`
(`server:tool` via `korenet.mcp_invoke`), else honest UNAVAILABLE. Never
claim a bank-side post that didn't get a <300 response. To post into a
bank's actual core ledger, repoint the member's `postingEndpoint` at the
CoreBanking.Connectors.Module (or OB gateway) and set `connectorId` +
`postingAccountId` — see "Posting contracts" below.

### Posting contracts
- `korenet-posting` (default for `/api/posting/` URLs): emits the
  KoreNet.Posting `PostingApplyRequest` shape.
- `core-banking-posting` (auto-detected for `/api/v1/connectors/` or
  `/api/v1/gateway/core-banking/` URLs, or set explicitly via
  `postingContract`): posts a LICK-signed `PostingExecutionRequest` to
  `CoreBanking.Connectors.Module` (`POST /api/v1/connectors/{connectorId}/posting/execute`).
  Required member fields: `connectorId`, `postingAccountId` (bank-side
  account; per-post `accountId` arg overrides). Optional:
  `postingAuthorizedBy` (default `nodedesk`), `postingLickEnv` (env var
  naming the LICK HMAC key; else `LICK_HMAC_KEY` / `KORE_LICK_HMAC_KEY`).
  The signature replicates `Common.Fabric.Security.LickSigner`:
  `hex(HMAC_SHA256(key, sigPayload + "\n" + unixTs))` over the
  pipe-delimited posting fields, key base64-decoded like `LICK:HmacKey`.
  Per-post optional fields on `crossing_create`/`bank_post`:
  `accountId`, `counterpartyAccount`, `counterpartyName`, `uetr`,
  `remittanceInfo` — carried into the posting payload.

All 51 members are pre-configured to
`POST http://127.0.0.1:8787/posting/api/posting/apply` (KoreNet.Posting
v7.7.7) with `postingContract: korenet-posting` — the desk emits the real
`PostingApplyRequest` (vaultId=member `bankTenantId`, epochId=`EP-YYYYMM`,
numeric PostingType DEBIT=0/CREDIT=1). Current upstream state: service
reachable (health + root OK) but HTTP 500 on all controller endpoints —
an upstream deployment issue; the desk reports the status verbatim.
